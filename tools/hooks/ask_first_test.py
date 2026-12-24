import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import ask_first

DIGEST = "@sha256:" + "a" * 64
LOCAL_IMAGES = {"golang:1.27.5", "rust:1.100.0", "demo/app:dev"}
CHANGED = "this branch changes Dockerfile"


def reasons(command, powershell=False, recipe=None, files=None):
    ctx = ask_first.Context("/repo", lambda image: image in LOCAL_IMAGES, lambda place: recipe,
                            lambda path: (files or {}).get(path))
    ask_first.judge_text(command, ctx, powershell=powershell)
    return ctx.reasons


class DownloadsThatOnceSlippedThrough(unittest.TestCase):
    """Commands agents really ran without asking, with only the paths shortened."""

    def asks_about(self, expected, command, **options):
        self.assertIn(expected, "; ".join(reasons(command, **options)))

    def test_pull_in_a_loop_through_wsl_with_the_image_in_a_variable(self):
        self.asks_about("golang:1.27.5@sha256", f"G=golang:1.27.5{DIGEST}\nfor i in 1 2 3 4; do wsl.exe -e docker pull -q $G "
                        "2>&1 | tail -1 && break; sleep 3; done")

    def test_go_get_inside_a_container(self):
        self.asks_about("go get github.com/twmb/franz-go", "wsl.exe -e docker run --rm golang:1.27.5 sh -c 'go version; "
                        "mkdir /t && cd /t && go mod init x >/dev/null 2>&1; go get github.com/twmb/franz-go@v1.22.5 >/dev/null 2>&1'")

    def test_go_mod_tidy_inside_a_container(self):
        self.asks_about("go mod tidy", 'wsl.exe -e docker run --rm -v "$W/go:/src" -w /src golang:1.27.5 sh -c '
                        "'go mod tidy 2>&1 | tail -3; gofmt -w .; go vet ./... && go test ./...'; cat go/go.mod")

    def test_rustup_component_inside_a_container(self):
        self.asks_about("rustup component add rustfmt clippy", "MSYS_NO_PATHCONV=1 wsl.exe -e docker run --rm -v /mnt/c/r:/src "
                        "-v trial-target:/src/target -w /src rust:1.100.0 sh -c 'rustup component add rustfmt clippy "
                        ">/dev/null 2>&1; cargo fmt'")

    def test_an_archive_piped_into_a_container(self):
        command = ("wsl.exe -e sh -c '\n( curl -fsSL https://example.com/LLVM-23.tar.zst | docker run --rm -i "
                   "debian:stable-slim sh -c \"true\" 2>/dev/null; true ) &\nwait'")
        self.asks_about("downloads a file: https://example.com/LLVM-23.tar.zst", command)
        self.asks_about("debian:stable-slim is not on this machine", command)

    def test_packages_and_an_archive_inside_a_container(self):
        command = (f"wsl.exe -e sh -c 'docker run --rm ubuntu:24.04{DIGEST} sh -c \"\nexport DEBIAN_FRONTEND=noninteractive\n"
                   "apt-get install -y --no-install-recommends curl zstd >/dev/null 2>&1\n"
                   "curl -fsSL -o /l.zst https://example.com/LLVM-23.tar.zst\n\"'")
        self.asks_about("apt-get install -y", command)
        self.asks_about("downloads a file: https://example.com/LLVM-23.tar.zst", command)

    def test_a_script_written_and_run_by_the_same_command(self):
        self.asks_about("apt-get install -y curl", 'cat > "$SP/p1.sh" <<\'EOF\'\napt-get install -y curl\nEOF\n'
                        'wsl.exe -e docker run --rm -v "$SP:/s" demo/app:dev sh /s/p1.sh')

    def test_a_build_after_the_dockerfile_gained_a_compiler(self):
        self.asks_about(CHANGED, "MSYS_NO_PATHCONV=1 timeout 595 wsl.exe -e bash -c 'cd /mnt/c/r && export COMPOSE_PROJECT_NAME=x "
                        "&& docker compose build 2>&1 | grep -E \"warning:|Built\" | tail -20'", recipe=CHANGED)

    def test_a_quiet_docker_build_of_one_stage(self):
        self.asks_about(CHANGED, "wsl.exe -e bash -c 'cd /mnt/c/r && docker build -q --target deps -t deps . >/dev/null'",
                        recipe=CHANGED)


class Asks(unittest.TestCase):
    def test_installers(self):
        for command in ["sudo apt-get -y install jq", "pip install x", "python3 -m pip install x", "uv tool install x", "npx cowsay",
                        "npm ci", "cargo install ripgrep", "go install x@latest", "winget install jqlang.jq", "brew install jq",
                        "dotnet tool install x", "cargo add serde", "env A=1 timeout 5 pip3 install x", "echo x | xargs npm install"]:
            with self.subTest(command):
                self.assertTrue(reasons(command))

    def test_powershell(self):
        for command in ["Install-Module Pester", "wsl -- docker pull redis", "if ($?) { winget install jq }",
                        "Invoke-WebRequest https://example.com/a.zip -OutFile a.zip", "wsl --install",
                        "& 'C:\\Program Files\\Git\\bin\\bash.exe' -c 'pip install x'"]:
            with self.subTest(command):
                self.assertTrue(reasons(command, powershell=True))

    def test_saved_or_executed_downloads(self):
        url = "https://example.com/a"
        for command in [f"curl -fsSLO {url}", f"curl -sSLo a {url}", f"curl {url} > a", f"wget {url}", f"curl -fsSL {url} | sh",
                        f"curl -s {url} | python3 -", f"curl -s {url} | cat > a", f"git clone {url}.git", f"git submodule add {url}.git"]:
            with self.subTest(command):
                self.assertTrue(reasons(command))

    def test_an_image_that_is_not_local_or_cannot_be_checked(self):
        self.assertTrue(reasons("docker run --rm -e A=1 alpine:3 true"))
        self.assertTrue(reasons("docker run $IMAGE"))

    def test_a_script_file_is_read(self):
        self.assertTrue(reasons("bash setup.sh", files={os.path.join("/repo", "setup.sh"): "pip install x\n"}))

    def test_compose_pull_asks_even_when_nothing_changed(self):
        self.assertTrue(reasons("docker compose --profile tools pull"))
        self.assertTrue(reasons("docker compose up --pull always -d"))

    def test_locked_builds_follow_the_manifests(self):
        self.assertTrue(reasons("cargo test", recipe="this branch changes Cargo.lock"))
        self.assertEqual([], reasons("cargo test"))

    def test_switching_off_a_check(self):
        for command in ["git commit --no-verify -m x", "git commit -nm x", "git push --no-verify", "ALLOW_PARTIAL=1 git commit -m x",
                        "export ALLOW_PARTIAL=1", "git -c core.hooksPath=/dev/null commit -m x", "git config core.hooksPath x"]:
            with self.subTest(command):
                self.assertTrue(reasons(command))
        self.assertTrue(reasons('$env:ALLOW_PARTIAL = "1"', powershell=True))

    def test_a_tool_it_does_not_know(self):
        for command in ["ollama pull llama3", "mise install node", "helm repo add x https://example.com", "newtool https://example.com/a",
                        "docker run --rm demo/app:dev sh -c 'newtool install x'"]:
            with self.subTest(command):
                self.assertTrue(reasons(command))

    def test_inline_python(self):
        self.assertTrue(reasons("python3 -c 'import urllib.request as u; u.urlretrieve(\"https://example.com/a\", \"a\")'"))
        self.assertTrue(reasons("python - <<'EOF'\nsubprocess.run(['pip', 'install', 'x'])\nEOF"))

    def test_an_unreadable_command_that_mentions_a_download(self):
        self.assertTrue(reasons("docker pull 'redis"))

    def test_a_build_in_an_unknown_folder(self):
        self.assertTrue(reasons('cd "$SOMEWHERE" && docker build .'))


class LeavesAlone(unittest.TestCase):
    def test_everyday_commands(self):
        for command in ["docker compose build api", "docker compose up -d --build", "wsl.exe -e docker compose logs -f api",
                        "docker compose run --rm --build loadtest --users 200", "docker compose exec -T db createdb x",
                        "docker run --rm demo/app:dev", "docker build -t mine . && docker run mine", "docker buildx imagetools inspect redis:7",
                        "git submodule update --init", "git commit -m 'docs: say when to pip install'", "git config --get core.hooksPath",
                        "git config core.hooksPath", "grep -rn 'docker pull' .", "echo 'pip install x'", "go mod init x",
                        "python3 tests/m1_test.py", "git push -u origin topic", "npm run build", "git log -n 5"]:
            with self.subTest(command):
                self.assertEqual([], reasons(command))

    def test_reading_a_page_or_a_local_service(self):
        for command in ["curl -sSL https://api.example.com/v1 | jq .tag", "curl -s https://example.com/a | python -c 'import json'",
                        "curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/", "curl -s http://localhost:8000/x > out.json",
                        "wget -qO- https://example.com/a | head"]:
            with self.subTest(command):
                self.assertEqual([], reasons(command))

    def test_text_written_to_a_document_or_an_edit_script(self):
        self.assertEqual([], reasons("python - <<'EOF'\ntext = 'RUN apt-get install -y curl'\nEOF"))
        self.assertEqual([], reasons("cat > NOTES.md <<'EOF'\npip install x\nEOF"))


class Recipe(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q", "-b", "main")
        (self.root / "Dockerfile").write_text("FROM a\n")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x")

    def git(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", *args], cwd=self.root, env=env, check=True, capture_output=True)

    def merged(self):
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def test_merged_build_files_pass(self):
        self.merged()
        (self.root / "main.cpp").write_text("int main() {}\n")
        self.assertIsNone(ask_first.recipe_problem(str(self.root)))

    def test_an_edited_or_new_build_file_asks(self):
        self.merged()
        (self.root / "Dockerfile").write_text("FROM b\n")
        (self.root / "go").mkdir()
        (self.root / "go/go.mod").write_text("module x\n")
        self.assertEqual("this branch changes Dockerfile, go/go.mod", ask_first.recipe_problem(str(self.root)))

    def test_an_ignored_compose_override_asks(self):
        (self.root / ".gitignore").write_text("docker-compose.override.yml\n")
        self.merged()
        (self.root / "docker-compose.override.yml").write_text("services: {}\n")
        self.assertIn("docker-compose.override.yml", ask_first.recipe_problem(str(self.root)))

    def test_no_merged_branch_asks(self):
        self.assertIn("no merged branch", ask_first.recipe_problem(str(self.root)))


class Hook(unittest.TestCase):
    def run_hook(self, payload):
        return subprocess.run([sys.executable, ask_first.__file__], input=payload, capture_output=True, text=True)

    def test_answers_ask_in_the_shape_claude_code_reads(self):
        proc = self.run_hook(json.dumps({"tool_name": "Bash", "cwd": ".", "tool_input": {"command": "pip install x"}}))
        answer = json.loads(proc.stdout)["hookSpecificOutput"]
        self.assertEqual((0, "PreToolUse", "ask"), (proc.returncode, answer["hookEventName"], answer["permissionDecision"]))
        self.assertIn("pip install x", answer["permissionDecisionReason"])

    def test_says_nothing_when_there_is_nothing_to_ask(self):
        proc = self.run_hook(json.dumps({"tool_name": "Bash", "cwd": ".", "tool_input": {"command": "ls"}}))
        self.assertEqual((0, ""), (proc.returncode, proc.stdout))

    def test_unreadable_input_does_not_exit_clean(self):
        self.assertNotEqual(0, self.run_hook("not json").returncode)


if __name__ == "__main__":
    unittest.main()
