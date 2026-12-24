import base64
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "beyin"))
import beyin


class LoadMemoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "hafiza").mkdir()

    def write(self, name, text, encoding="utf-8"):
        (self.root / "hafiza" / f"{name}.md").write_text(text, encoding=encoding)

    def test_load_order_and_headers(self):
        for name in beyin.FILES:
            self.write(name, f"{name} içeriği")
        out = beyin.load_memory(self.root)
        positions = [out.index(f"## {n}\n{n} içeriği") for n in ("ben", "kurallar", "son-oturum", "konular")]
        self.assertEqual(positions, sorted(positions))

    def test_missing_file_skipped(self):
        self.write("ben", "Şule, sınav İngilizce", encoding="utf-8-sig")
        self.assertEqual(beyin.load_memory(self.root), "## ben\nŞule, sınav İngilizce")

    def test_budget(self):
        for name in beyin.FILES:
            self.write(name, "BAŞ" + "x" * 50_000 + "SON")
        out = beyin.load_memory(self.root)
        self.assertLessEqual(len(out), 8000)
        for name in beyin.FILES:
            self.assertIn(f"## {name}\nBAŞ", out)
            self.assertIn(f"(kırpıldı: hafiza/{name}.md)", out)
        self.assertNotIn("SON", out)


class SearchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def note(self, name, text, encoding="utf-8"):
        path = self.root / "bilgi" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding=encoding)

    def paths(self, query):
        return [p for p, _ in beyin.search(self.root, query)]

    def test_turkish_case(self):
        self.assertEqual(beyin.words("İNGİLİZCE SINAVI"), beyin.words("ingilizce sınavı"))

    def test_dotless_i_folded(self):
        self.assertEqual(beyin.words("API Instagram"), beyin.words("api instagram"))

    def test_prefix_needs_four_letters(self):
        self.note("ders.md", "ders")
        self.note("kod.md", "kod")
        self.assertEqual(self.paths("dersler"), ["bilgi/ders.md"])
        self.assertEqual(self.paths("kodlar"), [])

    def test_filler_words(self):
        self.assertEqual(beyin.words(
            "tamam evet hayır HAYIR lütfen devam olsun yap yapalım istiyorum "
            "bak bakar lazım şunu bunlar the and for mısın"), set())

    def test_suffix(self):
        self.note("okul.md", "sınav tarihi haziranda")
        self.assertEqual(self.paths("sınavlar"), ["bilgi/okul.md"])

    def test_ranking_and_limit(self):
        for name in ("d", "c", "b"):
            self.note(f"{name}.md", "sınav notu")
        self.note("z.md", "sınav tarihi")
        self.assertEqual(self.paths("sınav tarihi"), ["bilgi/z.md", "bilgi/b.md", "bilgi/c.md"])

    def test_no_match(self):
        self.assertEqual(self.paths("sınav"), [])  # bilgi/ yok
        self.note("okul.md", "sınav tarihi")
        self.assertEqual(self.paths("kedi maması"), [])

    def test_stopwords_do_not_match(self):
        self.note("a.md", "bir şey için daha çok ama nasıl ve neden")
        self.assertEqual(self.paths("bana bir kedi için daha çok ama nasıl"), [])

    def test_relevant_part_and_limit(self):
        self.note("uzun.md", "sınav girişi\n\n" + "dolgu " * 500 + "\n\nsınav tarihi haziran\n\n" + "son " * 500)
        [(_, part)] = beyin.search(self.root, "sınav tarihi")
        self.assertTrue(part.startswith("sınav tarihi haziran"), part[:50])
        self.assertEqual(len(part), 800)

    def test_relevant_sentence_in_long_line(self):
        self.note("tek.md", "Dolgu cümlesi. " * 100 + "Sınav tarihi haziran.")
        self.assertEqual(beyin.search(self.root, "sınav"), [("bilgi/tek.md", "Sınav tarihi haziran.")])

    def test_turkish_file_name_nested_bom_and_unreadable(self):
        self.note("şule öz/ğü İ.md", "sınav İngilizce", encoding="utf-8-sig")
        (self.root / "bilgi" / "klasor.md").mkdir()  # okunamaz: atlanır
        self.assertEqual(beyin.search(self.root, "İNGİLİZCE"), [("bilgi/şule öz/ğü İ.md", "sınav İngilizce")])


CLIENTS = ("claude", "codex", "antigravity")
REASON = "Bitirmeden hafiza/son-oturum.md dosyasını bu oturumun özetiyle yeniden yaz."


def injected(client, out):
    if client == "antigravity":
        return out["injectSteps"][0]["systemMessage"]["systemMessage"]
    return out["hookSpecificOutput"]["additionalContext"]


def data_for(client, prompt=None, session="oturum-1"):
    antigravity = client == "antigravity"
    data = {"conversationId" if antigravity else "session_id": session}
    if prompt is not None:
        data["lastUserInput" if antigravity else "prompt"] = prompt
    return data


class HandleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "hafiza").mkdir()
        (self.root / "bilgi").mkdir()
        (self.root / "hafiza" / "ben.md").write_text("Şule", encoding="utf-8")
        (self.root / "bilgi" / "okul.md").write_text("sınav tarihi haziran", encoding="utf-8")

    def handle(self, client, event, prompt=None, **extra):
        return beyin.handle(client, event, data_for(client, prompt) | extra, self.root)

    def state(self):
        [path] = (self.root / ".durum").glob("*.json")
        return json.loads(path.read_text(encoding="utf-8"))

    def reset(self):
        shutil.rmtree(self.root / ".durum", ignore_errors=True)

    def stopped(self, client="claude", **extra):
        """start + üç farklı istem; son-oturum.md oturumdan eski."""
        summary = self.root / "hafiza" / "son-oturum.md"
        summary.write_text("eski", encoding="utf-8")
        os.utime(summary, (0, 0))
        self.handle(client, "start")
        for i in range(3):
            self.handle(client, "prompt", f"istem {i}")
        return self.handle(client, "stop", **extra)

    def test_start_shape(self):
        for client in CLIENTS:
            out = self.handle(client, "start")
            text = beyin.load_memory(self.root)
            if client == "antigravity":
                self.assertEqual(out, {"injectSteps": [{"systemMessage": {"systemMessage": text}}]})
            else:
                self.assertEqual(out, {"hookSpecificOutput": {
                    "hookEventName": "SessionStart", "additionalContext": text}})

    def test_start_without_memory_is_none(self):
        (self.root / "hafiza" / "ben.md").unlink()
        self.assertIsNone(self.handle("claude", "start"))

    def test_start_keeps_existing_state(self):
        self.handle("claude", "start")
        self.handle("claude", "prompt", "merhaba")
        before = self.state()
        self.handle("claude", "start")
        self.assertEqual(self.state(), before)

    def test_prompt_match_and_no_match(self):
        for client in CLIENTS:
            self.reset()
            self.handle(client, "start")
            out = self.handle(client, "prompt", "sınav ne zaman")
            self.assertIn("bilgi/okul.md\nsınav tarihi haziran", injected(client, out))
            self.assertNotIn("Şule", injected(client, out))
            if client != "antigravity":
                self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
            self.assertIsNone(self.handle(client, "prompt", "kedi maması"))
            self.assertEqual(self.state()["prompts"], 2)

    def test_prompt_budget(self):
        for i in range(3):
            (self.root / "bilgi" / f"{'u' * 200}{i}.md").write_text("sınav " * 500, encoding="utf-8")
        self.handle("antigravity", "start")
        for name in beyin.FILES:
            (self.root / "hafiza" / f"{name}.md").write_text("x" * 5000, encoding="utf-8")
        self.reset()
        out = self.handle("antigravity", "prompt", "sınav")
        self.assertLessEqual(len(injected("antigravity", out)), 8000)

    def test_antigravity_dedupes_prompt(self):
        self.handle("antigravity", "start")
        self.assertIsNotNone(self.handle("antigravity", "prompt", "sınav"))
        self.assertIsNone(self.handle("antigravity", "prompt", "sınav"))
        self.assertEqual(self.state()["prompts"], 1)

    def test_antigravity_first_prompt_without_start_loads_memory(self):
        out = self.handle("antigravity", "prompt", "sınav")
        text = injected("antigravity", out)
        self.assertIn("## ben\nŞule", text)
        self.assertIn("bilgi/okul.md", text)
        self.assertIsNone(self.handle("antigravity", "prompt", "sınav"))

    def test_stop_blocks_once(self):
        for client in CLIENTS:
            self.reset()
            decision = "continue" if client == "antigravity" else "block"
            self.assertEqual(self.stopped(client), {"decision": decision, "reason": REASON})
            self.assertIsNone(self.handle(client, "stop"))

    def test_stop_quiet_under_three_prompts(self):
        self.handle("claude", "start")
        for i in range(2):
            self.handle("claude", "prompt", f"istem {i}")
        self.assertIsNone(self.handle("claude", "stop"))
        self.assertFalse(self.state()["asked"])

    def test_stop_quiet_without_state(self):
        self.assertIsNone(self.handle("claude", "stop"))

    def test_stop_quiet_when_summary_written(self):
        self.stopped()
        self.reset()
        self.handle("claude", "start")
        for i in range(3):
            self.handle("claude", "prompt", f"istem {i}")
        summary = self.root / "hafiza" / "son-oturum.md"
        os.utime(summary, (self.state()["start"] + 5,) * 2)
        self.assertIsNone(self.handle("claude", "stop"))

    def test_stop_respects_loop_flag(self):
        for client, flag in (("claude", "stop_hook_active"), ("codex", "stop_hook_active"),
                             ("antigravity", "continuationActive")):
            self.reset()
            self.assertIsNone(self.stopped(client, **{flag: True}))

    def test_missing_session_and_corrupt_state(self):
        self.assertIsNone(beyin.handle("claude", "prompt", {}, self.root))
        [path] = (self.root / ".durum").glob("*.json")
        for bad in ("{", "[]", "{}"):
            path.write_text(bad, encoding="utf-8")
            self.assertIsNone(beyin.handle("claude", "stop", {}, self.root))
            beyin.handle("claude", "prompt", {"prompt": "merhaba"}, self.root)
            self.assertEqual(self.state()["prompts"], 1)


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "Şule Öz beyin"
        self.root.mkdir()
        shutil.copy(beyin.__file__, self.root / "beyin.py")
        (self.root / "bilgi").mkdir()
        (self.root / "bilgi" / "okul.md").write_text("sınav İngilizce", encoding="utf-8")

    def run_hook(self, client, event, stdin):
        # PYTHONIOENCODING yok sayılmalı: betik utf-8'i kendisi ayarlar
        env = os.environ | {"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
        return subprocess.run(
            [sys.executable, str(self.root / "beyin.py"), "hook", client, event],
            input=stdin.encode("utf-8"), capture_output=True, env=env, timeout=30)

    def test_utf8_round_trip_and_root(self):
        payload = json.dumps(data_for("claude", "İNGİLİZCE sınavı"), ensure_ascii=False)
        done = self.run_hook("claude", "prompt", payload)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("sınav İngilizce", injected("claude", json.loads(done.stdout.decode("utf-8"))))
        self.assertTrue((self.root / ".durum").is_dir())

    def test_none_output(self):
        self.assertEqual(self.run_hook("codex", "stop", "{}").stdout, b"")
        self.assertEqual(self.run_hook("antigravity", "stop", "{}").stdout.strip(), b"{}")

    def test_bad_stdin_exits_zero(self):
        for client in CLIENTS:
            for event in ("start", "prompt", "stop"):
                for stdin in ("", "{", "[]"):
                    done = self.run_hook(client, event, stdin)
                    self.assertEqual(done.returncode, 0, (client, event, stdin, done.stderr))
                    if client == "antigravity":
                        json.loads(done.stdout)

    def test_bad_arguments_exit_zero(self):
        done = self.run_hook("başka", "olay", "{}")
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stdout, b"")


CONFIGS = (".claude/settings.json", ".codex/hooks.json", ".agents/hooks.json")


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Şule Öz beyni"
        self.root.mkdir()
        shutil.copy(beyin.__file__, self.root / "beyin.py")

    def config(self, name):
        return json.loads((self.root / name).read_text(encoding="utf-8"))

    def test_install_writes_three(self):
        self.assertEqual(beyin.install(self.root), [self.root / name for name in CONFIGS])
        claude, codex, antigravity = map(self.config, CONFIGS)
        events = {"SessionStart": "start", "UserPromptSubmit": "prompt", "Stop": "stop"}
        script = str(self.root / "beyin.py")
        self.assertEqual(list(claude["hooks"]), list(events))
        self.assertEqual(list(codex["hooks"]), list(events))
        for name, event in events.items():
            self.assertEqual(claude["hooks"][name], [{"hooks": [{
                "type": "command", "command": sys.executable,
                "args": [script, "hook", "claude", event]}]}])
            argv = [sys.executable, script, "hook", "codex", event]
            self.assertEqual(codex["hooks"][name], [{"hooks": [{
                "type": "command", "command": shlex.join(argv),
                "commandWindows": beyin.win_command(argv)}]}])
        self.assertEqual(list(antigravity), ["penguen-hafizasi"])
        join = beyin.win_command if os.name == "nt" else shlex.join
        self.assertEqual(antigravity["penguen-hafizasi"], {
            name: [{"type": "command", "command": join([sys.executable, script, "hook", "antigravity", event])}]
            for name, event in (("SessionStart", "start"), ("PreInvocation", "prompt"), ("Stop", "stop"))})

    def test_win_command(self):
        command = beyin.win_command(["C:/a b/py.exe", "O'Brien \u2019 Şule"])
        head, encoded = command.rsplit(" ", 1)
        self.assertEqual(head, "powershell.exe -NoProfile -NonInteractive -EncodedCommand")
        self.assertIn("& 'C:/a b/py.exe' 'O''Brien \u2019\u2019 Şule'",
                      base64.b64decode(encoded).decode("utf-16-le"))

    def test_install_twice_is_same(self):
        beyin.install(self.root)
        first = [(self.root / name).read_bytes() for name in CONFIGS]
        beyin.install(self.root)
        self.assertEqual([(self.root / name).read_bytes() for name in CONFIGS], first)

    def test_install_accepts_own_encoded_command_only(self):
        # betik yolu yalnız base64 içinde: dosya yine bizim sayılmalı
        path = self.root / ".agents" / "hooks.json"
        path.parent.mkdir()
        command = beyin.win_command(["python", "eski/beyin.py", "hook", "antigravity", "stop"])
        path.write_text(json.dumps({"penguen-hafizasi": {"Stop": [{"command": command}]}}), encoding="utf-8")
        beyin.install(self.root)
        self.assertIn("SessionStart", self.config(".agents/hooks.json")["penguen-hafizasi"])

    def test_install_keeps_foreign_config(self):
        foreign = (b'{"hooks": {}}', b"beyin.py {bozuk", b"\xff beyin.py",
                   json.dumps({"command": beyin.win_command(["baska.py"])}).encode())
        for name in CONFIGS:
            for content in foreign:
                for config in CONFIGS:
                    shutil.rmtree((self.root / config).parent, ignore_errors=True)
                path = self.root / name
                path.parent.mkdir()
                path.write_bytes(content)
                with self.assertRaises(SystemExit) as caught:
                    beyin.install(self.root)
                self.assertIn(str(path), str(caught.exception))
                self.assertEqual(path.read_bytes(), content)
                self.assertEqual([c for c in CONFIGS if (self.root / c).exists()], [name])

    def assert_kept(self, name, config):
        path = self.root / name
        path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        before = [(self.root / c).read_bytes() for c in CONFIGS]
        with self.assertRaises(SystemExit) as caught:
            beyin.install(self.root)
        self.assertIn(str(path), str(caught.exception))
        self.assertIn("elle", str(caught.exception))
        self.assertEqual([(self.root / c).read_bytes() for c in CONFIGS], before)

    def test_install_keeps_user_additions_to_our_config(self):
        beyin.install(self.root)
        name = CONFIGS[0]
        ours = (self.root / name).read_text(encoding="utf-8")
        theirs = {"type": "command", "command": "echo benim"}
        script = str(self.root / "beyin.py")
        edits = (
            lambda c: c.update(permissions={"allow": ["Bash"]}),
            lambda c: c["hooks"].update(PreToolUse=[{"hooks": [theirs]}]),
            lambda c: c["hooks"]["Stop"][0]["hooks"].append(theirs),
            lambda c: c["hooks"]["Stop"][0]["hooks"].append(
                {"type": "command", "command": f"{shlex.join(['py', script, 'hook', 'claude', 'stop'])} && echo"}),
            lambda c: c["hooks"]["Stop"][0].update(matcher="x"),
            lambda c: c["hooks"]["Stop"][0]["hooks"][0].update(timeout=5),
        )
        for edit in edits:
            config = json.loads(ours)
            edit(config)
            self.assert_kept(name, config)

    def test_install_write_error_is_short_message(self):
        with mock.patch.object(Path, "write_text", side_effect=PermissionError(13, "izin yok")):
            with self.assertRaises(SystemExit) as caught:
                beyin.install(self.root)
        self.assertIn("yazılamadı", str(caught.exception))
        self.assertIn(str(self.root / CONFIGS[0]), str(caught.exception))

    def test_generated_command_runs(self):
        (self.root / "bilgi").mkdir()
        (self.root / "bilgi" / "okul.md").write_text("sınav İngilizce", encoding="utf-8")
        beyin.install(self.root)
        claude, codex, antigravity = map(self.config, CONFIGS)
        claude = claude["hooks"]["UserPromptSubmit"][0]["hooks"][0]
        codex = codex["hooks"]["UserPromptSubmit"][0]["hooks"][0]
        env = os.environ | {"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
        for client, command, shell in (
                ("claude", [claude["command"], *claude["args"]], False),
                ("codex", codex["commandWindows" if os.name == "nt" else "command"], True),
                ("antigravity", antigravity["penguen-hafizasi"]["PreInvocation"][0]["command"], True)):
            payload = json.dumps(data_for(client, "İNGİLİZCE sınavı", session=client), ensure_ascii=False)
            done = subprocess.run(command, shell=shell, input=payload.encode("utf-8"),
                                  capture_output=True, env=env, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("sınav İngilizce", injected(client, json.loads(done.stdout.decode("utf-8-sig"))))
            self.assertEqual(done.stderr, b"", client)

    def test_cli_kur(self):
        run = lambda: subprocess.run([sys.executable, str(self.root / "beyin.py"), "kur"],
                                     capture_output=True, timeout=30)
        done = run()
        self.assertEqual(done.returncode, 0, done.stderr)
        for name in CONFIGS:
            self.assertIn(str(self.root / name), done.stdout.decode("utf-8"))
        (self.root / CONFIGS[0]).write_text("{}", encoding="utf-8")
        done = run()
        self.assertEqual(done.returncode, 1)
        self.assertIn(str(self.root / CONFIGS[0]), done.stderr.decode("utf-8"))


class CatalogTest(unittest.TestCase):
    def test_catalog_rows(self):
        katalog = Path(__file__).resolve().parents[1] / "katalog"
        for name in ("repolar", "skiller", "pluginler"):
            lines = (katalog / f"{name}.md").read_text(encoding="utf-8").splitlines()
            table = [line for line in lines if line.startswith("|")]
            self.assertGreater(len(table), 2, name)
            for line in table[2:]:  # başlık ve ayraç hariç
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                self.assertEqual(len(cells), 6, line)
                self.assertRegex(cells[0], r"^\[[^\]]+\]\(https://[^)\s]+\)$")
                self.assertIn(cells[4], ("denendi", "denenmedi"), line)
                self.assertRegex(cells[5], r"^\d{4}-\d{2}-\d{2}$")


if __name__ == "__main__":
    unittest.main()
