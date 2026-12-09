import UIKit
import WebKit
import Photos

enum WebModule {
    case paint
    case cad3d
    case cad2d

    var folder: String {
        switch self {
        case .paint: return "paint"
        case .cad3d: return "solidcraft"
        case .cad2d: return "cadcraft"
        }
    }

    var title: String {
        switch self {
        case .paint: return "画泥打码"
        case .cad3d: return "CAD 3D · SolidCraft"
        case .cad2d: return "CAD 2D · CADCraft"
        }
    }

    var missingText: String {
        switch self {
        case .paint: return "画泥资产缺失（构建时未打包）。"
        case .cad3d: return "SolidCraft Web 资产缺失：本次构建未产出 WASM 包，详见 build-report.md。"
        case .cad2d: return "CADCraft Web 资产缺失：本次构建未产出 WASM 包（待批准编译克隆源码后重编），详见 build-report.md。"
        }
    }
}

final class WebModuleViewController: UIViewController, WKScriptMessageHandler, WKNavigationDelegate {
    private let module: WebModule
    private var webView: WKWebView!
    private var pendingInjection: (() -> Void)?

    init(module: WebModule) {
        self.module = module
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    override func viewDidLoad() {
        super.viewDidLoad()
        title = module.title
        view.backgroundColor = .systemBackground
        navigationItem.rightBarButtonItem = UIBarButtonItem(
            image: UIImage(systemName: "folder"),
            style: .plain,
            target: self,
            action: #selector(openPicker)
        )
        navigationItem.rightBarButtonItem?.accessibilityLabel = "打开文件"

        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []
        // Serve bundle assets over a custom scheme: file:// pages cannot
        // fetch() sibling WASM or import ES modules in WKWebView (opaque
        // origin), which left the CAD tabs stuck on their loading screen.
        config.setURLSchemeHandler(AssetSchemeHandler(), forURLScheme: AssetSchemeHandler.scheme)
        config.userContentController.add(self, name: "savePhoto")
        config.userContentController.add(self, name: "openFilePicker")
        // Surface JS errors on screen so a stuck module is diagnosable.
        let errorScript = WKUserScript(source: """
        (function(){
          function show(msg){
            var d=document.getElementById('threeinone-error');
            if(!d){d=document.createElement('div');d.id='threeinone-error';
              d.style.cssText='position:fixed;top:0;left:0;right:0;z-index:99999;background:rgba(180,0,0,.92);color:#fff;font:12px monospace;padding:8px;white-space:pre-wrap;word-break:break-all';
              (document.body||document.documentElement).appendChild(d);}
            d.textContent+=msg+'\\n';
          }
          window.addEventListener('error',function(e){show('Error: '+(e.message||e.type)+' @ '+(e.filename||'')+':'+(e.lineno||''));});
          window.addEventListener('unhandledrejection',function(e){show('Rejected: '+((e.reason&&e.reason.message)||e.reason));});
        })();
        """, injectionTime: .atDocumentStart, forMainFrameOnly: true)
        config.userContentController.addUserScript(errorScript)

        webView = WKWebView(frame: .zero, configuration: config)
        webView.navigationDelegate = self
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        webView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(webView)
        NSLayoutConstraint.activate([
            webView.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
            webView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            webView.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            webView.bottomAnchor.constraint(equalTo: view.bottomAnchor),
        ])
        loadModule()
    }

    @objc private func openPicker() {
        (tabBarController as? RootTabBarController)?.presentDocumentPicker()
    }

    private func loadModule() {
        guard let dir = Bundle.main.url(forResource: module.folder, withExtension: nil, subdirectory: "WebAssets") else {
            showMissing()
            return
        }
        let index = dir.appendingPathComponent("index.html")
        guard FileManager.default.fileExists(atPath: index.path) else {
            showMissing()
            return
        }
        let url = URL(string: "\(AssetSchemeHandler.scheme)://app/\(module.folder)/index.html")!
        webView.load(URLRequest(url: url))
    }

    private func showMissing() {
        let html = """
        <!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
        <style>body{font-family:-apple-system,sans-serif;margin:24px;color:#333}h1{font-size:18px}p{line-height:1.6}</style></head>
        <body><h1>资产未打包</h1><p>\(module.missingText)</p></body></html>
        """
        webView.loadHTMLString(html, baseURL: nil)
    }

    // MARK: - File injection

    func injectImage(url: URL) {
        guard let data = try? Data(contentsOf: url) else { return }
        let b64 = data.base64EncodedString()
        let name = url.lastPathComponent.replacingOccurrences(of: "'", with: "")
        let js = "window.__injectImage && window.__injectImage('\(b64)', '\(name)')"
        runWhenReady(js)
    }

    func injectFile(url: URL) {
        guard let data = try? Data(contentsOf: url) else { return }
        let b64 = data.base64EncodedString()
        let name = url.lastPathComponent.replacingOccurrences(of: "'", with: "")
        // CAD web apps open files via their own <input type=file>; synthesize a File
        // and dispatch it so the app's own open-file handler consumes it.
        let js = """
        (function(){
          function b64ToBytes(b){var s=atob(b);var a=new Uint8Array(s.length);for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);return a;}
          var bytes=b64ToBytes('\(b64)');
          var file=new File([bytes],'\(name)');
          if (window.__injectFile) { window.__injectFile(file); return; }
          var input=document.querySelector('input[type=file]');
          if (input) {
            var dt=new DataTransfer(); dt.items.add(file); input.files=dt.files;
            input.dispatchEvent(new Event('change',{bubbles:true}));
            input.dispatchEvent(new Event('input',{bubbles:true}));
          }
        })();
        """
        runWhenReady(js)
    }

    private func runWhenReady(_ js: String) {
        if webView.isLoading {
            pendingInjection = { [weak self] in self?.webView.evaluateJavaScript(js, completionHandler: nil) }
        } else {
            webView.evaluateJavaScript(js, completionHandler: nil)
        }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        pendingInjection?()
        pendingInjection = nil
    }

    // MARK: - JS bridge

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        switch message.name {
        case "savePhoto":
            guard let dataURL = message.body as? String,
                  let comma = dataURL.firstIndex(of: ","),
                  let data = Data(base64Encoded: String(dataURL[dataURL.index(after: comma)...])),
                  let image = UIImage(data: data) else { return }
            PHPhotoLibrary.requestAuthorization(for: .addOnly) { [weak self] status in
                guard status == .authorized || status == .limited else {
                    DispatchQueue.main.async { self?.toast("没有相册写入权限，请在系统设置中允许。") }
                    return
                }
                PHPhotoLibrary.shared().performChanges {
                    PHAssetChangeRequest.creationRequestForAsset(from: image)
                } completionHandler: { ok, _ in
                    DispatchQueue.main.async { self?.toast(ok ? "已保存到相册。" : "保存到相册失败。") }
                }
            }
        case "openFilePicker":
            openPicker()
        default:
            break
        }
    }

    private func toast(_ text: String) {
        let alert = UIAlertController(title: nil, message: text, preferredStyle: .alert)
        present(alert, animated: true)
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.4) { alert.dismiss(animated: true) }
    }
}

/// Serves the bundled WebAssets directory over a custom URL scheme so that
/// ES-module imports and fetch() of WASM files work with a real origin and
/// correct MIME types (file:// gives an opaque origin and blocks both).
final class AssetSchemeHandler: NSObject, WKURLSchemeHandler {
    static let scheme = "threeinone"

    private var root: URL? {
        Bundle.main.url(forResource: "WebAssets", withExtension: nil)
    }

    private static let mimeTypes: [String: String] = [
        "html": "text/html", "htm": "text/html",
        "js": "text/javascript", "mjs": "text/javascript",
        "css": "text/css",
        "wasm": "application/wasm",
        "json": "application/json", "webmanifest": "application/manifest+json",
        "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
        "gif": "image/gif", "svg": "image/svg+xml", "webp": "image/webp",
        "ico": "image/x-icon",
        "gz": "application/gzip",
        "txt": "text/plain", "md": "text/plain",
        "woff": "font/woff", "woff2": "font/woff2", "ttf": "font/ttf", "otf": "font/otf",
    ]

    func webView(_ webView: WKWebView, start urlSchemeTask: WKURLSchemeTask) {
        guard let url = urlSchemeTask.request.url, let root else {
            urlSchemeTask.didFailWithError(NSError(domain: "AssetSchemeHandler", code: 404))
            return
        }
        var path = url.path.removingPercentEncoding ?? url.path
        if path.hasPrefix("/") { path.removeFirst() }
        if path.isEmpty || path.hasSuffix("/") { path += "index.html" }
        let fileURL = root.appendingPathComponent(path).standardizedFileURL
        guard fileURL.path.hasPrefix(root.standardizedFileURL.path),
              let handle = try? FileHandle(forReadingFrom: fileURL) else {
            urlSchemeTask.didFailWithError(NSError(domain: "AssetSchemeHandler", code: 404))
            return
        }
        let size = (try? handle.seekToEnd()) ?? 0
        try? handle.seek(toOffset: 0)
        let ext = fileURL.pathExtension.lowercased()
        let mime = Self.mimeTypes[ext] ?? "application/octet-stream"
        let response = URLResponse(url: url, mimeType: mime, expectedContentLength: Int(size), textEncodingName: nil)
        urlSchemeTask.didReceive(response)
        // Stream in chunks so a 217 MB WASM does not spike memory.
        let chunkSize = 1 << 20
        while true {
            let chunk: Data
            do { chunk = try handle.read(upToCount: chunkSize) ?? Data() }
            catch { urlSchemeTask.didFailWithError(error); try? handle.close(); return }
            if chunk.isEmpty { break }
            urlSchemeTask.didReceive(chunk)
        }
        try? handle.close()
        urlSchemeTask.didFinish()
    }

    func webView(_ webView: WKWebView, stop urlSchemeTask: WKURLSchemeTask) {}
}
