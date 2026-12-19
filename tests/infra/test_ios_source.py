import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "build-ios-source.py"


def load_builder_module():
    spec = importlib.util.spec_from_file_location("build_ios_source", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def make_release(
    tag: str,
    *,
    published_at: str = "2026-12-19T20:49:18Z",
    updated_at: str = "2026-12-19T21:09:44Z",
    size: int = 7869025,
    digest: str | None = "sha256:" + ("a" * 64),
    body: str = "### 更新内容\n- **新增** 自动记忆刷新\n\n<!-- unsigned-ipa -->\n### Unsigned iOS IPA\n\n`BlackBox-0.5.0-unsigned.ipa` 是无签名 iOS 构建(0.5.0 (1)),未内置 API 地址。",
    draft: bool = False,
    prerelease: bool = False,
    include_ipa: bool = True,
) -> dict:
    ver = tag.lstrip("v")
    assets = []
    if include_ipa:
        asset = {
            "name": f"BlackBox-{ver}-unsigned.ipa",
            "size": size,
            "updated_at": updated_at,
            "browser_download_url": f"https://github.com/HenMie/BlackBox/releases/download/{tag}/BlackBox-{ver}-unsigned.ipa",
        }
        if digest is not None:
            asset["digest"] = digest
        assets.append(asset)
        assets.append(
            {
                "name": f"BlackBox-{ver}-unsigned.ipa.sha256",
                "size": 94,
                "updated_at": updated_at,
                "browser_download_url": f"https://github.com/HenMie/BlackBox/releases/download/{tag}/BlackBox-{ver}-unsigned.ipa.sha256",
            }
        )
    return {
        "tag_name": tag,
        "html_url": f"https://github.com/HenMie/BlackBox/releases/tag/{tag}",
        "published_at": published_at,
        "created_at": published_at,
        "draft": draft,
        "prerelease": prerelease,
        "body": body,
        "assets": assets,
    }


class TestIosSoftwareSourceBuilder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_builder_module()

    def test_read_project_metadata_reads_app_target_only(self):
        meta = self.mod.read_project_metadata(REPO_ROOT)
        self.assertEqual(meta.bundle_identifier, "com.henmie.blackbox")
        self.assertEqual(meta.min_os_version, "26.0")
        self.assertEqual(meta.display_name, "黑匣子")
        self.assertIn("NSPhotoLibraryAddUsageDescription", meta.privacy_permissions)

    def test_build_site_emits_universal_source_and_landing_page(self):
        releases = [
            make_release("v0.4.0", include_ipa=False),
            make_release(
                "v0.5.0",
                published_at="2026-12-19T20:49:18Z",
                updated_at="2026-12-19T21:09:44Z",
                size=7869025,
                digest="sha256:" + ("1" * 64),
            ),
            make_release(
                "v0.6.0-rc1",
                published_at="2026-12-21T10:00:00Z",
                updated_at="2026-12-21T10:05:00Z",
                size=8000000,
                prerelease=True,
            ),
            make_release(
                "v0.5.1",
                published_at="2026-12-20T08:00:00Z",
                updated_at="2026-12-20T08:15:00Z",
                size=7900123,
                digest="sha256:" + ("2" * 64),
                body="修复对话滚动抖动\n<!-- unsigned-ipa -->\n`BlackBox-0.5.1-unsigned.ipa` 是无签名 iOS 构建(0.5.1 (2))",
            ),
            make_release("v0.9.0", draft=True, size=9999999),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            payload = self.mod.build_site(
                repo="HenMie/BlackBox",
                site_base_url="https://henmie.github.io/BlackBox",
                output_dir=out_dir,
                repo_root=REPO_ROOT,
                raw_releases=releases,
            )

            self.assertTrue((out_dir / "appstore.json").is_file())
            self.assertTrue((out_dir / "icon.png").is_file())
            self.assertTrue((out_dir / "index.html").is_file())
            self.assertTrue((out_dir / ".nojekyll").is_file())

            loaded = json.loads((out_dir / "appstore.json").read_text(encoding="utf-8"))
            self.assertEqual(loaded, payload)
            self.assertEqual(loaded["sourceURL"], "https://henmie.github.io/BlackBox/appstore.json")
            self.assertEqual(loaded["iconURL"], "https://henmie.github.io/BlackBox/icon.png")
            self.assertEqual(loaded["sourceicon"], "https://henmie.github.io/BlackBox/icon.png")
            self.assertEqual(loaded["tintColor"], "#A95536")
            self.assertEqual(len(loaded["apps"]), 1)

            app = loaded["apps"][0]
            self.assertEqual(app["bundleIdentifier"], "com.henmie.blackbox")
            self.assertEqual(app["version"], "0.5.1")
            self.assertEqual(app["buildVersion"], "2")
            self.assertEqual(app["versionDate"], "2026-12-20T16:15:00+08:00")
            self.assertEqual(app["size"], 7900123)
            self.assertIsInstance(app["size"], int)
            self.assertEqual(app["type"], 1)
            self.assertEqual(app["isLanZouCloud"], 0)
            self.assertEqual(app["lock"], "0")
            self.assertIn("修复对话滚动抖动", app["versionDescription"])
            self.assertNotIn("<!-- unsigned-ipa -->", app["versionDescription"])
            self.assertIn("2" * 64, app["versionDescription"])

            versions = app["versions"]
            self.assertEqual([v["version"] for v in versions], ["0.5.1", "0.5.0"])
            self.assertEqual(versions[0]["downloadURL"], app["downloadURL"])
            self.assertEqual(versions[0]["size"], app["size"])
            self.assertEqual(versions[0]["date"], app["versionDate"])

            html_text = (out_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("https://henmie.github.io/BlackBox/appstore.json", html_text)
            self.assertIn("altstore://source?url=https%3A%2F%2Fhenmie.github.io%2FBlackBox%2Fappstore.json", html_text)
            self.assertIn("sidestore://source?url=https%3A%2F%2Fhenmie.github.io%2FBlackBox%2Fappstore.json", html_text)
            self.assertIn("feather://source/https://henmie.github.io/BlackBox/appstore.json", html_text)

    def test_include_prereleases_marks_beta_and_preserves_single_app_entry(self):
        releases = [
            make_release("v0.5.0", prerelease=False),
            make_release("v0.6.0-rc1", prerelease=True, published_at="2026-12-21T01:00:00Z"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            payload = self.mod.build_site(
                repo="HenMie/BlackBox",
                site_base_url="https://henmie.github.io/BlackBox",
                output_dir=Path(tmp),
                repo_root=REPO_ROOT,
                raw_releases=releases,
                include_prereleases=True,
            )
            self.assertEqual(len(payload["apps"]), 1)
            versions = payload["apps"][0]["versions"]
            self.assertEqual([v["version"] for v in versions], ["0.6.0-rc1", "0.5.0"])
            self.assertTrue(versions[0].get("beta"))
            self.assertNotIn("beta", versions[1])

    def test_download_proxy_prefix_rewrites_urls_and_rejects_unsafe_prefixes(self):
        releases = [make_release("v0.5.0")]
        with tempfile.TemporaryDirectory() as tmp:
            payload = self.mod.build_site(
                repo="HenMie/BlackBox",
                site_base_url="https://henmie.github.io/BlackBox",
                output_dir=Path(tmp),
                repo_root=REPO_ROOT,
                raw_releases=releases,
                download_proxy_prefix="https://gh-mirror.example.com",
            )
            expected = (
                "https://gh-mirror.example.com/"
                "https://github.com/HenMie/BlackBox/releases/download/v0.5.0/BlackBox-0.5.0-unsigned.ipa"
            )
            self.assertEqual(payload["apps"][0]["downloadURL"], expected)
            self.assertEqual(payload["apps"][0]["versions"][0]["downloadURL"], expected)

        for unsafe in [
            "http://mirror.example.com",
            "https://localhost:8443",
            "https://127.0.0.1/proxy",
            "https://192.168.1.10/proxy",
            "https://user:pass@mirror.example.com",
            "https://mirror.example.com/?foo=bar",
        ]:
            with self.subTest(unsafe=unsafe):
                with self.assertRaises(ValueError):
                    self.mod.validate_download_proxy_prefix(unsafe)

    def test_html_output_escapes_untrusted_release_strings(self):
        releases = [
            make_release(
                "v0.5.0",
                body='<script>alert("xss")</script>',
            )
        ]
        releases[0]["tag_name"] = 'v0.5.0<img src=x onerror=alert(1)>'
        releases[0]["html_url"] = "https://github.com/HenMie/BlackBox/releases/tag/v0.5.0"
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            self.mod.build_site(
                repo="HenMie/BlackBox",
                site_base_url="https://henmie.github.io/BlackBox",
                output_dir=out_dir,
                repo_root=REPO_ROOT,
                raw_releases=releases,
            )
            html_text = (out_dir / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("<img src=x onerror=alert(1)>", html_text)
            self.assertIn("&lt;img src=x onerror=alert(1)&gt;", html_text)

    def test_empty_ipa_releases_fails_explicitly(self):
        releases = [make_release("v0.4.0", include_ipa=False)]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self.mod.build_site(
                    repo="HenMie/BlackBox",
                    site_base_url="https://henmie.github.io/BlackBox",
                    output_dir=Path(tmp),
                    repo_root=REPO_ROOT,
                    raw_releases=releases,
                )

    def test_ios_source_workflow_exists_and_wires_pages_deploy(self):
        wf_path = REPO_ROOT / ".github" / "workflows" / "ios-source.yml"
        self.assertTrue(wf_path.is_file(), "Missing .github/workflows/ios-source.yml")
        content = wf_path.read_text(encoding="utf-8")
        self.assertIn("workflow_run:", content)
        self.assertIn("Release, Publish Docker & iOS IPA", content)
        self.assertIn("workflow_dispatch:", content)
        self.assertIn("pages: write", content)
        self.assertIn("id-token: write", content)
        self.assertIn("scripts/build-ios-source.py", content)
        self.assertIn("IOS_SOURCE_DOWNLOAD_PROXY_PREFIX", content)
        self.assertIn("actions/deploy-pages@", content)


if __name__ == "__main__":
    unittest.main()
