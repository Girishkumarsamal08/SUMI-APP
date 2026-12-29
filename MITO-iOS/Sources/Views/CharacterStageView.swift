import SwiftUI
import AVFoundation
import CoreImage

final class BlackKeyVideoContainerView: UIView {
    let playerLayer = AVPlayerLayer()

    override init(frame: CGRect) {
        super.init(frame: frame)
        backgroundColor = .clear
        isOpaque = false
        playerLayer.backgroundColor = UIColor.clear.cgColor
        playerLayer.isOpaque = false
        playerLayer.videoGravity = .resizeAspect
        layer.addSublayer(playerLayer)
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        playerLayer.frame = bounds
    }
}

public struct CharacterStageView: UIViewRepresentable {
    public let videoName: String

    public init(videoName: String) {
        self.videoName = videoName
    }

    public func makeUIView(context: Context) -> BlackKeyVideoContainerView {
        let view = BlackKeyVideoContainerView()
        let player = AVQueuePlayer()
        player.isMuted = true
        view.playerLayer.player = player
        context.coordinator.load(videoName: videoName, into: player)
        return view
    }

    public func updateUIView(_ uiView: BlackKeyVideoContainerView, context: Context) {
        guard let player = uiView.playerLayer.player as? AVQueuePlayer else { return }
        if context.coordinator.currentName != videoName {
            context.coordinator.load(videoName: videoName, into: player)
        }
    }

    public func makeCoordinator() -> Coordinator {
        Coordinator()
    }

    public final class Coordinator {
        var looper: AVPlayerLooper?
        var currentName: String = ""

        private static let keyKernel: CIColorKernel? = {
            let src = """
            kernel vec4 chromaBlack(__sample s) {
                float maxRGB = max(s.r, max(s.g, s.b));
                float a = smoothstep(0.015, 0.06, maxRGB);
                return vec4(s.rgb * a, a * s.a);
            }
            """
            return CIColorKernel(source: src)
        }()

        func load(videoName: String, into player: AVQueuePlayer) {
            looper?.disableLooping()
            player.removeAllItems()

            let candidates = [videoName, videoName.capitalized, videoName.lowercased()]
            var url: URL?
            for name in candidates {
                if let path = Bundle.main.path(forResource: name, ofType: "mp4") {
                    url = URL(fileURLWithPath: path)
                    break
                }
            }
            guard let videoURL = url else { return }

            let asset = AVAsset(url: videoURL)
            let item = AVPlayerItem(asset: asset)
            let comp = AVVideoComposition(asset: asset) { req in
                let src = req.sourceImage
                if let kernel = Coordinator.keyKernel,
                   let out = kernel.apply(extent: src.extent, arguments: [src]) {
                    req.finish(with: out, context: nil)
                } else {
                    req.finish(with: src, context: nil)
                }
            }
            item.videoComposition = comp
            looper = AVPlayerLooper(player: player, templateItem: item)
            player.play()
            currentName = videoName
        }
    }
}
