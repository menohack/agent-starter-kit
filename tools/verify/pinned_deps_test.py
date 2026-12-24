import unittest

import pinned_deps

DIGEST = "@sha256:" + "a" * 64

PINNED = f"""# syntax=docker/dockerfile:1
FROM ubuntu:24.04{DIGEST} AS base
RUN apt-get update \\
 && apt-get install -y --no-install-recommends git=1:2.43.0-1ubuntu7 python3=3.12.3-0ubuntu2
RUN curl -fsSLo /tmp/task.tgz https://example.com/task.tgz \\
 && echo "{"b" * 64}  /tmp/task.tgz" | sha256sum -c - \\
 && tar -xzf /tmp/task.tgz -C /usr/local/bin
RUN pip install --require-hashes -r requirements.txt
RUN npm ci
FROM base AS dev
FROM scratch
"""


class Dockerfile(unittest.TestCase):
    def test_passes_a_fully_pinned_file(self):
        self.assertEqual([], pinned_deps.dockerfile_problems("Dockerfile", PINNED))

    def test_refuses_a_tag_without_a_digest(self):
        found = pinned_deps.dockerfile_problems("Dockerfile", "FROM ubuntu:latest\n")
        self.assertIn("not pinned", found[0])

    def test_refuses_piping_a_download_into_a_shell(self):
        found = pinned_deps.dockerfile_problems("Dockerfile", f"FROM x{DIGEST}\nRUN curl -fsSL https://x.sh | bash\n")
        self.assertEqual(2, len(found))
        self.assertIn("pipes a download into a shell", found[0])

    def test_refuses_an_unchecked_download_split_across_lines(self):
        text = f"FROM x{DIGEST}\nRUN wget https://x/tool \\\n  && chmod +x tool\n"
        self.assertEqual(["Dockerfile:2: downloads without checking a SHA-256 (sha256sum -c) in the same RUN"],
                         pinned_deps.dockerfile_problems("Dockerfile", text))

    def test_refuses_unpinned_packages(self):
        text = (f"FROM x{DIGEST}\nRUN apt-get install -y git=1:2.43 curl && pip install requests\n"
                "RUN npm install\n")
        found = pinned_deps.dockerfile_problems("Dockerfile", text)
        self.assertEqual(3, len(found))
        self.assertIn("curl", found[0])

    def test_a_package_named_curl_is_not_a_download(self):
        text = f"FROM x{DIGEST}\nRUN apt-get install -y curl=8.5.0-2ubuntu10 wget=1.21.4-1ubuntu4\n"
        self.assertEqual([], pinned_deps.dockerfile_problems("Dockerfile", text))


    def test_a_remote_add_needs_a_checksum_or_a_commit(self):
        commit = "c" * 40
        text = (f"FROM x{DIGEST}\nADD https://x.dev/a.tgz /a\nADD --checksum=sha256:{'b' * 64} \\\n    https://x.dev/a.tgz /a\n"
                f"ADD https://x.dev/r.git#v1 /r\nADD https://x.dev/r.git#{commit} /r\nADD local.txt /l\n")
        found = pinned_deps.dockerfile_problems("Dockerfile", text)
        self.assertEqual(["Dockerfile:2", "Dockerfile:5"], [p.split(": ")[0] for p in found])


class Compose(unittest.TestCase):
    def test_refuses_a_tag_directly_or_through_an_anchor(self):
        text = "x-redis: &redis-image redis:7\nservices:\n  a:\n    image: postgres:17\n  b:\n    image: *redis-image\n    restart: always\n"
        self.assertEqual(["c.yml:4: image postgres:17 is not pinned by @sha256: digest",
                          "c.yml:6: image redis:7 is not pinned by @sha256: digest"], pinned_deps.compose_problems("c.yml", text))

    def test_passes_a_digest_and_an_image_the_service_builds(self):
        text = (f"x-redis: &redis-image redis:7{DIGEST}\nservices:\n  a:\n    image: *redis-image\n  b:\n    image: demo/b:${{TAG}}\n"
                f"    build:\n      context: .\n  c:\n    build: .\n    image: demo/c\n  d:\n    image: \"haproxy:3{DIGEST}\"  # edge\n")
        self.assertEqual([], pinned_deps.compose_problems("c.yml", text))

    def test_a_neighbour_that_builds_does_not_excuse_a_tag(self):
        text = "services:\n  a:\n    build: .\n  b:\n    image: redis:7\n  c:\n    build: .\n"
        self.assertEqual(1, len(pinned_deps.compose_problems("c.yml", text)))

    def test_compose_files_are_found_by_name(self):
        self.assertIsNotNone(pinned_deps.problems_for("deploy/docker-compose.override.yml", ""))
        self.assertIsNotNone(pinned_deps.problems_for("compose.yaml", ""))
        self.assertIsNone(pinned_deps.problems_for("Taskfile.yml", ""))


class OtherFiles(unittest.TestCase):
    def test_requirements_need_a_pin_and_a_hash(self):
        text = "requests==2.32.3 \\\n    --hash=sha256:abc\nurllib3==2.2.2\nidna>=3\n"
        found = pinned_deps.requirements_problems("requirements.txt", text)
        self.assertEqual(["requirements.txt:3: urllib3 has no --hash=", "requirements.txt:4: idna is not pinned with =="],
                         found)

    def test_devcontainer_image_needs_a_digest(self):
        self.assertEqual(1, len(pinned_deps.devcontainer_problems("d.json", '{"image": "mcr.microsoft.com/x:1"}')))
        self.assertEqual([], pinned_deps.devcontainer_problems("d.json", '// c\n{"build": {"dockerfile": "Dockerfile"}}'))

    def test_submodules_must_not_follow_a_branch(self):
        text = '[submodule "lib"]\n\tpath = lib\n\turl = https://x/lib.git\n\tbranch = main\n'
        self.assertEqual(1, len(pinned_deps.gitmodules_problems(".gitmodules", text)))

    def test_ignores_files_it_does_not_check(self):
        self.assertIsNone(pinned_deps.problems_for("src/Dockerfile.md", "FROM x"))
        self.assertIsNotNone(pinned_deps.problems_for("docker/game.Dockerfile", "FROM x"))


if __name__ == "__main__":
    unittest.main()
