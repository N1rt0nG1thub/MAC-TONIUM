"""Native desktop window launcher for MAC-TONIUM (macOS WKWebView / AppKit + fallbacks)."""

from __future__ import annotations

import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Optional

from ..config import Paths, get_paths


SWIFT_NATIVE_WINDOW_SOURCE = r'''
import Cocoa
import WebKit

class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var window: NSWindow!
    var webView: WKWebView!
    let targetURL: URL
    let iconPath: String?

    init(url: URL, iconPath: String?) {
        self.targetURL = url
        self.iconPath = iconPath
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        if let path = iconPath, let img = NSImage(contentsOfFile: path) {
            NSApp.applicationIconImage = img
        }

        let screenFrame = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let w: CGFloat = min(1360, screenFrame.width * 0.88)
        let h: CGFloat = min(880, screenFrame.height * 0.88)
        let rect = NSRect(
            x: screenFrame.midX - w / 2,
            y: screenFrame.midY - h / 2,
            width: w,
            height: h
        )

        window = NSWindow(
            contentRect: rect,
            styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
            backing: .buffered,
            defer: false
        )
        window.title = "MAC-TONIUM"
        window.titlebarAppearsTransparent = true
        window.titleVisibility = .hidden
        window.minSize = NSSize(width: 980, height: 640)
        window.isOpaque = false
        window.backgroundColor = NSColor.clear
        window.appearance = NSAppearance(named: .darkAqua)
        window.isMovableByWindowBackground = true
        window.delegate = self

        let rootBounds = window.contentView!.bounds
        let effectView = NSVisualEffectView(frame: rootBounds)
        effectView.autoresizingMask = [.width, .height]
        effectView.blendingMode = .behindWindow
        effectView.material = .hudWindow
        effectView.state = .active
        window.contentView = effectView

        let config = WKWebViewConfiguration()
        config.preferences.setValue(true, forKey: "developerExtrasEnabled")
        webView = WKWebView(frame: effectView.bounds, configuration: config)
        webView.autoresizingMask = [.width, .height]
        webView.setValue(false, forKey: "drawsBackground")

        if let glassCls = NSClassFromString("NSGlassEffectView") as? NSView.Type {
            let glassView = glassCls.init(frame: effectView.bounds)
            glassView.autoresizingMask = [.width, .height]
            effectView.addSubview(glassView)
            glassView.addSubview(webView)
        } else {
            effectView.addSubview(webView)
        }
        setupMenu()

        webView.load(URLRequest(url: targetURL))
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return true
    }

    @objc func reloadPage(_ sender: Any?) {
        webView.reload()
    }

    func setupMenu() {
        let mainMenu = NSMenu()

        let appItem = NSMenuItem()
        mainMenu.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "About MAC-TONIUM", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(withTitle: "Reload", action: #selector(reloadPage(_:)), keyEquivalent: "r")
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(withTitle: "Hide MAC-TONIUM", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        appMenu.addItem(withTitle: "Quit MAC-TONIUM", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu

        let editItem = NSMenuItem()
        mainMenu.addItem(editItem)
        let editMenu = NSMenu(title: "Edit")
        editMenu.addItem(withTitle: "Cut", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        editMenu.addItem(withTitle: "Copy", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        editMenu.addItem(withTitle: "Paste", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        editMenu.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = editMenu

        NSApp.mainMenu = mainMenu
    }
}

let args = CommandLine.arguments
guard args.count >= 2, let url = URL(string: args[1]) else {
    fputs("Usage: MacToniumWindow <url> [icon_path]\n", stderr)
    exit(1)
}
let iconPath = args.count >= 3 ? args[2] : nil
let app = NSApplication.shared
let delegate = AppDelegate(url: url, iconPath: iconPath)
app.delegate = delegate
app.run()
'''


def _find_chromium_app_browser() -> Optional[str]:
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    for cand in candidates:
        if Path(cand).exists():
            return cand
    return None


def compile_macos_native_window(paths: Optional[Paths] = None) -> Optional[Path]:
    """Compile the native Swift/WKWebView macOS window binary (cached in `cache_dir`)."""
    if sys.platform != "darwin":
        return None
    swiftc = shutil.which("swiftc")
    if not swiftc:
        return None

    paths = (paths or get_paths()).ensure()
    bin_dir = paths.cache_dir / "native-ui"
    bin_dir.mkdir(parents=True, exist_ok=True)
    swift_file = bin_dir / "MacToniumWindow.swift"
    bin_file = bin_dir / "MacToniumWindow"

    existing = swift_file.read_text(encoding="utf-8") if swift_file.exists() else ""
    if bin_file.exists() and existing == SWIFT_NATIVE_WINDOW_SOURCE:
        return bin_file

    swift_file.write_text(SWIFT_NATIVE_WINDOW_SOURCE, encoding="utf-8")
    proc = subprocess.run(
        [swiftc, "-O", "-framework", "Cocoa", "-framework", "WebKit", str(swift_file), "-o", str(bin_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and bin_file.exists():
        return bin_file
    return None


def launch_native_window(
    url: str,
    title: str = "MAC-TONIUM",
    paths: Optional[Paths] = None,
    force_browser: bool = False,
) -> str:
    """Open MAC-TONIUM in a native desktop window (with graceful fallbacks).

    Returns the backend used: 'pywebview', 'macos-wkwebview', 'chromium-app', or 'browser'.
    """
    if force_browser:
        webbrowser.open(url)
        return "browser"

    # 1. Optional pywebview if user installed it
    try:
        import webview  # type: ignore

        webview.create_window(
            title,
            url,
            width=1320,
            height=860,
            min_size=(980, 640),
            background_color="#050814",
        )
        webview.start()
        return "pywebview"
    except Exception:
        pass

    # 2. Zero-dependency native macOS Cocoa + WKWebView window
    if sys.platform == "darwin":
        icon_path = Path(__file__).resolve().parent / "static" / "logo.png"
        native_bin = compile_macos_native_window(paths=paths)
        if native_bin and native_bin.exists():
            cmd = [str(native_bin), url]
            if icon_path.exists():
                cmd.append(str(icon_path))
            subprocess.run(cmd, check=False)
            return "macos-wkwebview"

        # 3. Standalone app-mode Chromium window (no tabs / no URL bar)
        chrome = _find_chromium_app_browser()
        if chrome:
            subprocess.Popen([chrome, f"--app={url}", "--window-size=1320,860"])
            return "chromium-app"

    # 4. Final fallback: system browser
    webbrowser.open(url)
    return "browser"
