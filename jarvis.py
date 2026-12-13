def _scan_worker(self):
        noise_words = (
            "unins", "uninstall", "update", "updater", "crash", "reporter",
            "helper", "service", "daemon", "setup", "install", "redist",
            "vcredist", "webview", "cef", "node", "pythonw", "git-bash",
            "conhost", "wsl", "adb", "ffmpeg", "7z", "elevate", "launcher"
        )
        scan_dirs = [
            Path(os.environ.get("ProgramFiles", "C:\\Program Files")),
            Path(os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")),
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs",
        ]

        found = []
        blocked = 0
        seen_names = set()

        for root_dir in scan_dirs:
            if not root_dir or not root_dir.exists():
                continue
            for app_folder in root_dir.iterdir():
                if not app_folder.is_dir():
                    continue
                for exe in app_folder.rglob("*.exe"):
                    # Keep scan shallow enough to stay fast and avoid deep sub-tools
                    if len(exe.relative_to(app_folder).parts) > 3:
                        continue
                    stem = exe.stem
                    low_stem = stem.lower()
                    low_full = str(exe).lower()

                    if is_game_app(stem, low_full):
                        blocked += 1
                        continue

                    if any(w in low_stem for w in noise_words) or len(stem) < 2:
                        continue

                    # Prefer a clean title-cased software name without trailing version/helper tags
                    clean_name = stem.replace("_", " ").replace("-", " ").strip()
                    key = clean_name.lower()
                    if key in seen_names:
                        continue
                    seen_names.add(key)

                    found.append({"name": clean_name, "path": str(exe)})
                    if len(found) >= 40:
                        break
                if len(found) >= 40:
                    break
            if len(found) >= 40:
                break

        found.sort(key=lambda item: item["name"].lower())
        self.blocked_count = blocked
        self.after(0, lambda: self._show_permission_dialog(found, blocked))
