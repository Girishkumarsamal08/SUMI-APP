import SwiftUI
import AppKit

/// Loads Sumi's transparent 3D-model PNG sprites (including isolated waving arm & cozy bed!)
final class SumiSpriteLoader {
    static let shared = SumiSpriteLoader()
    private var cache: [String: NSImage] = [:]

    private init() {
        for name in [
            "front", "side", "back", "wave", "wave_body", "wave_arm",
            "laugh", "listen", "speak", "think", "walk_stride", "sleep", "sleep_bed", "sit_chair"
        ] {
            _ = image(named: name)
        }
    }

    func image(named name: String) -> NSImage? {
        if let cached = cache[name] { return cached }
        if let url = Bundle.main.url(forResource: name, withExtension: "png", subdirectory: "sprites"),
           let img = NSImage(contentsOf: url) {
            cache[name] = img
            return img
        }
        if let url = Bundle.main.url(forResource: name, withExtension: "png"),
           let img = NSImage(contentsOf: url) {
            cache[name] = img
            return img
        }
        let bundleParent = Bundle.main.bundleURL.deletingLastPathComponent().path
        for path in [
            "\(bundleParent)/Resources/sumi/sprites/\(name).png",
            "\(FileManager.default.currentDirectoryPath)/Resources/sumi/sprites/\(name).png",
            "/Users/girishkumarsamal/Downloads/MITO app/Resources/sumi/sprites/\(name).png",
        ] {
            if FileManager.default.fileExists(atPath: path), let img = NSImage(contentsOfFile: path) {
                cache[name] = img
                return img
            }
        }
        return nil
    }
}

/// Cute 3D-shaded pastel-pink & cream wooden chair that rises smoothly beneath Sumi when she sits!
struct CozyChairProp: View {
    let progress: Double // 0 -> 1

    var body: some View {
        ZStack(alignment: .bottom) {
            // Wooden chair legs
            HStack(spacing: 54) {
                RoundedRectangle(cornerRadius: 4)
                    .fill(LinearGradient(colors: [Color(red: 0.87, green: 0.74, blue: 0.59), Color(red: 0.72, green: 0.58, blue: 0.44)], startPoint: .leading, endPoint: .trailing))
                    .frame(width: 9, height: 48)
                RoundedRectangle(cornerRadius: 4)
                    .fill(LinearGradient(colors: [Color(red: 0.87, green: 0.74, blue: 0.59), Color(red: 0.72, green: 0.58, blue: 0.44)], startPoint: .leading, endPoint: .trailing))
                    .frame(width: 9, height: 48)
            }
            .offset(y: -2)

            // Cushioned backrest
            RoundedRectangle(cornerRadius: 24)
                .fill(LinearGradient(colors: [Color(red: 1.0, green: 0.86, blue: 0.90), Color(red: 0.95, green: 0.74, blue: 0.81)], startPoint: .top, endPoint: .bottom))
                .frame(width: 96, height: 78)
                .overlay(RoundedRectangle(cornerRadius: 24).stroke(Color.white.opacity(0.65), lineWidth: 2))
                .shadow(color: Color.black.opacity(0.16), radius: 5, y: 3)
                .offset(y: -52)

            // Seat cushion
            RoundedRectangle(cornerRadius: 12)
                .fill(LinearGradient(colors: [Color(red: 1.0, green: 0.92, blue: 0.94), Color(red: 0.93, green: 0.70, blue: 0.78)], startPoint: .top, endPoint: .bottom))
                .frame(width: 102, height: 22)
                .overlay(RoundedRectangle(cornerRadius: 12).stroke(Color.white.opacity(0.6), lineWidth: 1.5))
                .shadow(color: Color.black.opacity(0.20), radius: 4, y: 2)
                .offset(y: -38)
        }
        .scaleEffect(x: 0.75 + 0.25 * progress, y: max(0.01, progress), anchor: .bottom)
        .opacity(progress)
    }
}

struct CharacterView: View {
    @ObservedObject var stateStore = MITOStateStore.shared

    var body: some View {
        ZStack(alignment: .bottom) {
            // Subtle ground shadow (no white box!)
            Ellipse()
                .fill(Color.black.opacity(stateStore.currentState == .sleeping ? 0.26 : 0.22))
                .frame(width: stateStore.bedProgress > 0.3 ? 196 : 84, height: 14)
                .blur(radius: 5)
                .offset(y: -3)

            // 1. Real 3D Cozy Armchair Sitting Sprite (rising smoothly beneath Sumi when relaxing!)
            if stateStore.chairProgress > 0.02, stateStore.bedProgress < 0.85,
               let sitImg = SumiSpriteLoader.shared.image(named: "sit_chair") {
                Image(nsImage: sitImg)
                    .resizable()
                    .interpolation(.high)
                    .aspectRatio(contentMode: .fit)
                    .frame(width: 196, height: 248)
                    .scaleEffect(
                        x: (stateStore.facingLeft ? -1.0 : 1.0) * (0.88 + 0.12 * stateStore.chairProgress) * stateStore.scaleX,
                        y: (0.76 + 0.24 * stateStore.chairProgress) * stateStore.scaleY,
                        anchor: .bottom
                    )
                    .offset(y: -CGFloat(stateStore.bobOffset * 0.35))
                    .opacity(min(1.0, stateStore.chairProgress) * max(0.0, 1.0 - stateStore.bedProgress * 1.4))
                    .shadow(color: Color.black.opacity(0.28), radius: 6, x: 0, y: 4)
            }

            // 2. Cozy Bed Sleep Animation (inspired by user's chibii.tofu reference!)
            if stateStore.bedProgress > 0.02, let bedImg = SumiSpriteLoader.shared.image(named: "sleep_bed") {
                ZStack {
                    Image(nsImage: bedImg)
                        .resizable()
                        .interpolation(.high)
                        .aspectRatio(contentMode: .fit)
                        .frame(width: 224, height: 158)
                        .scaleEffect(x: stateStore.scaleX, y: stateStore.scaleY, anchor: .bottom)
                        .offset(y: CGFloat((1.0 - stateStore.bedProgress) * 60.0))
                        .opacity(stateStore.bedProgress)
                        .shadow(color: Color.black.opacity(0.28), radius: 6, x: 0, y: 4)

                    // Floating gentle Z z Z rising above her head
                    let p = stateStore.zzzPhase
                    let p1 = p.truncatingRemainder(dividingBy: 2.4)
                    let p2 = (p + 0.8).truncatingRemainder(dividingBy: 2.4)
                    let p3 = (p + 1.6).truncatingRemainder(dividingBy: 2.4)
                    Text("z")
                        .font(.system(size: 13, weight: .bold, design: .rounded))
                        .foregroundColor(.white.opacity(0.92))
                        .shadow(color: .black.opacity(0.55), radius: 3)
                        .offset(x: -18 + CGFloat(sin(p * 1.4) * 5), y: -62 - CGFloat(p1 * 24))
                        .opacity(stateStore.bedProgress * max(0, 1.0 - p1 / 2.4))
                    Text("Z")
                        .font(.system(size: 17, weight: .bold, design: .rounded))
                        .foregroundColor(Color(red: 0.84, green: 0.87, blue: 1.0))
                        .shadow(color: .black.opacity(0.55), radius: 3)
                        .offset(x: -6 + CGFloat(cos(p * 1.2) * 6), y: -74 - CGFloat(p2 * 26))
                        .opacity(stateStore.bedProgress * max(0, 1.0 - p2 / 2.4))
                    Text("Z")
                        .font(.system(size: 21, weight: .heavy, design: .rounded))
                        .foregroundColor(Color(red: 0.78, green: 0.82, blue: 1.0))
                        .shadow(color: .black.opacity(0.55), radius: 3)
                        .offset(x: 8 + CGFloat(sin(p * 1.0) * 7), y: -84 - CGFloat(p3 * 28))
                        .opacity(stateStore.bedProgress * max(0, 1.0 - p3 / 2.4))
                }
                .padding(.bottom, 6)
            }

            // 3. Standing / Walking / Listening / Speaking / ARM-ONLY Waving Sumi
            if stateStore.bedProgress < 0.85 && stateStore.chairProgress < 0.5 {
                let standOpacity = max(0.0, 1.0 - stateStore.bedProgress * 1.4) * max(0.0, 1.0 - stateStore.chairProgress * 2.0)

                Group {
                    if stateStore.isWavingArm,
                       let bodyImg = SumiSpriteLoader.shared.image(named: "wave_body"),
                       let armImg = SumiSpriteLoader.shared.image(named: "wave_arm") {
                        // *** ONLY HER FOREARM & HAND WAVE — HEAD, TORSO & LEGS STAY 100% STILL! ***
                        ZStack {
                            Image(nsImage: bodyImg)
                                .resizable()
                                .interpolation(.high)
                                .aspectRatio(contentMode: .fit)
                            Image(nsImage: armImg)
                                .resizable()
                                .interpolation(.high)
                                .aspectRatio(contentMode: .fit)
                                .rotationEffect(
                                    .degrees(stateStore.waveArmAngle),
                                    anchor: UnitPoint(x: 136.0 / 512.0, y: 374.0 / 720.0)
                                )
                        }
                        .frame(width: 175, height: 235)
                        .scaleEffect(x: stateStore.scaleX, y: stateStore.scaleY, anchor: .bottom)
                        .shadow(color: Color.black.opacity(0.24), radius: 5, x: 0, y: 3)
                    } else if let nsImage = SumiSpriteLoader.shared.image(named: stateStore.activeSprite == "sleep_bed" ? "sleep" : stateStore.activeSprite) {
                        Image(nsImage: nsImage)
                            .resizable()
                            .interpolation(.high)
                            .aspectRatio(contentMode: .fit)
                            .frame(width: 175, height: 235)
                            .scaleEffect(
                                x: (stateStore.facingLeft ? -1.0 : 1.0) * stateStore.scaleX,
                                y: stateStore.scaleY,
                                anchor: .bottom
                            )
                            .rotationEffect(.degrees(stateStore.tiltDegrees), anchor: .bottom)
                            .offset(y: -CGFloat(stateStore.bobOffset))
                            .shadow(color: Color.black.opacity(0.24), radius: 5, x: 0, y: 3)
                    }
                }
                .opacity(standOpacity)
            }
        }
        .frame(width: 244, height: 256, alignment: .bottom)
        .background(Color.clear)
    }
}
