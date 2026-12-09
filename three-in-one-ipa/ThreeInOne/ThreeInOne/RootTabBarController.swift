import UIKit
import UniformTypeIdentifiers

final class RootTabBarController: UITabBarController, UIDocumentPickerDelegate {
    private let paintVC = WebModuleViewController(module: .paint)
    private let cad3dVC = WebModuleViewController(module: .cad3d)
    private let cad2dVC = WebModuleViewController(module: .cad2d)

    override func viewDidLoad() {
        super.viewDidLoad()
        paintVC.tabBarItem = UITabBarItem(title: "画泥", image: UIImage(systemName: "paintbrush.pointed"), tag: 0)
        cad3dVC.tabBarItem = UITabBarItem(title: "CAD 3D", image: UIImage(systemName: "cube"), tag: 1)
        cad2dVC.tabBarItem = UITabBarItem(title: "CAD 2D", image: UIImage(systemName: "square.grid.3x3"), tag: 2)
        viewControllers = [paintVC, cad3dVC, cad2dVC].map { UINavigationController(rootViewController: $0) }
        selectedIndex = 0
    }

    /// Open the system document picker; the picked file is routed by extension.
    func presentDocumentPicker() {
        let types: [UTType] = [.image, .data]
        let picker = UIDocumentPickerViewController(forOpeningContentTypes: types, asCopy: true)
        picker.delegate = self
        picker.allowsMultipleSelection = false
        present(picker, animated: true)
    }

    func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
        guard let url = urls.first else { return }
        route(url: url)
    }

    /// Entry point for files handed over by other apps ("Open in" / share).
    func openExternal(url: URL) {
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        let tmp = FileManager.default.temporaryDirectory.appendingPathComponent(url.lastPathComponent)
        try? FileManager.default.removeItem(at: tmp)
        do {
            try FileManager.default.copyItem(at: url, to: tmp)
            route(url: tmp)
        } catch {
            route(url: url)
        }
    }

    func route(url: URL) {
        let ext = url.pathExtension.lowercased()
        switch ext {
        case "step", "stp", "iges", "igs", "stl", "3mf", "obj", "sc":
            selectedIndex = 1
            cad3dVC.injectFile(url: url)
        case "dwg", "dxf":
            selectedIndex = 2
            cad2dVC.injectFile(url: url)
        case "png", "jpg", "jpeg", "heic", "webp", "gif", "bmp", "tiff":
            selectedIndex = 0
            paintVC.injectImage(url: url)
        default:
            let alert = UIAlertController(title: "不支持的文件类型", message: ".\(ext) 暂不支持。支持：图片、STEP/STL 等 3D 文件、DWG/DXF 图纸。", preferredStyle: .alert)
            alert.addAction(UIAlertAction(title: "好", style: .default))
            present(alert, animated: true)
        }
    }
}
