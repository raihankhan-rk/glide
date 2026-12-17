import AppKit
import SwiftUI

private struct Snapshot: Decodable {
    struct Check: Decodable {
        let name: String
        let state: String
        let detail: String
        let fix: String
        let go: String
    }

    let paused: Bool
    let live: Bool
    let summary: String
    let checks: [Check]?
}

extension Color {
    fileprivate init(_ rgb: UInt32) {
        self.init(
            red: Double(rgb >> 16) / 255,
            green: Double((rgb >> 8) & 255) / 255,
            blue: Double(rgb & 255) / 255
        )
    }

    fileprivate static let ink = Color(0x292639)
    fileprivate static let muted = Color(0x706c80)
    fileprivate static let iris = Color(0x654dae)
    fileprivate static let rule = Color(0xe9e6ed)
}

/// The ridge lines live in a 600 × 126 artboard. Keep the sun circular as the window grows.
private struct Morning: View {
    var body: some View {
        Canvas { context, size in
            let bounds = CGRect(origin: .zero, size: size)
            let sky = Path(bounds)
            context.fill(
                sky,
                with: .linearGradient(
                    Gradient(colors: [Color(0xc4c6ef), Color(0xf4dfed), Color(0xffe6cf)]),
                    startPoint: .zero, endPoint: CGPoint(x: 0, y: size.height * 0.73)
                ))
            let sun = CGPoint(x: size.width * 0.78, y: size.height * 0.46)
            context.fill(
                sky,
                with: .radialGradient(
                    Gradient(colors: [
                        Color(0xffcb92), Color(0xffdec2).opacity(0.85), Color(0xffdec2).opacity(0.001),
                    ]),
                    center: sun, startRadius: 0, endRadius: 136
                ))
            let disk = CGRect(x: sun.x - 23, y: sun.y - 23, width: 46, height: 46)
            context.fill(
                Path(ellipseIn: disk),
                with: .linearGradient(
                    Gradient(colors: [Color(0xfff5d6), Color(0xffcb99)]),
                    startPoint: disk.origin, endPoint: CGPoint(x: sun.x, y: disk.maxY)
                ))

            context.scaleBy(x: size.width / 600, y: size.height / 126)
            for (x, y, w) in [(424.0, 57.0, 44.0), (441, 61, 31), (496, 48, 57), (523, 44, 19)] {
                let wisp = CGRect(x: x, y: y, width: w, height: 1.4)
                context.fill(Path(ellipseIn: wisp), with: .color(Color(0xfff6e3).opacity(0.65)))
            }
            func ridge(_ start: CGFloat, _ top: UInt32, _ base: UInt32, draw: (inout Path) -> Void) {
                var path = Path()
                path.move(to: CGPoint(x: 0, y: start))
                draw(&path)
                path.addLine(to: CGPoint(x: 600, y: 126))
                path.addLine(to: CGPoint(x: 0, y: 126))
                path.closeSubpath()
                context.fill(
                    path,
                    with: .linearGradient(
                        Gradient(colors: [Color(top), Color(base)]),
                        startPoint: CGPoint(x: 0, y: path.boundingRect.minY),
                        endPoint: CGPoint(x: 0, y: 126)
                    ))
            }
            ridge(104, 0xc5b9e2, 0xffdfd6) { path in
                path.addCurve(
                    to: CGPoint(x: 332, y: 54), control1: CGPoint(x: 175, y: 112),
                    control2: CGPoint(x: 285, y: 43))
                path.addCurve(
                    to: CGPoint(x: 491, y: 72), control1: CGPoint(x: 401, y: 68),
                    control2: CGPoint(x: 427, y: 85))
                path.addCurve(
                    to: CGPoint(x: 600, y: 45), control1: CGPoint(x: 535, y: 64),
                    control2: CGPoint(x: 558, y: 42))
            }
            ridge(113, 0xada9dc, 0xf3e4ee) { path in
                path.addCurve(
                    to: CGPoint(x: 295, y: 67), control1: CGPoint(x: 149, y: 122),
                    control2: CGPoint(x: 196, y: 33))
                path.addCurve(
                    to: CGPoint(x: 600, y: 65), control1: CGPoint(x: 445, y: 114),
                    control2: CGPoint(x: 520, y: 65))
            }
            ridge(144, 0x9291cf, 0xe0d5f3) { path in
                path.addCurve(
                    to: CGPoint(x: 381, y: 85), control1: CGPoint(x: 276, y: 117),
                    control2: CGPoint(x: 333, y: 78))
                path.addCurve(
                    to: CGPoint(x: 600, y: 47), control1: CGPoint(x: 498, y: 102),
                    control2: CGPoint(x: 513, y: 54))
            }
            ridge(119, 0x8986c6, 0xc2b9e7) { path in
                path.addCurve(
                    to: CGPoint(x: 331, y: 101), control1: CGPoint(x: 181, y: 137),
                    control2: CGPoint(x: 211, y: 61))
                path.addCurve(
                    to: CGPoint(x: 600, y: 84), control1: CGPoint(x: 457, y: 145),
                    control2: CGPoint(x: 529, y: 77))
            }
            ridge(139, 0x716db2, 0x9e94d3) { path in
                path.addCurve(
                    to: CGPoint(x: 600, y: 83), control1: CGPoint(x: 404, y: 105),
                    control2: CGPoint(x: 477, y: 155))
            }
            for (x, y, span) in [(375.0, 35.0, 5.0), (394, 29, 7), (413, 39, 4)] {
                var bird = Path()
                bird.move(to: CGPoint(x: x - span, y: y - 1))
                bird.addQuadCurve(to: CGPoint(x: x, y: y + 2), control: CGPoint(x: x - 2, y: y - 1))
                bird.addQuadCurve(to: CGPoint(x: x + span, y: y - 3), control: CGPoint(x: x + 1, y: y - 2))
                context.stroke(
                    bird, with: .color(Color(0x645d89)), style: StrokeStyle(lineWidth: 1.1, lineCap: .round))
            }
            let haze = Color(0xf2effb)
            context.fill(
                Path(CGRect(x: 0, y: 0, width: 600, height: 126)),
                with: .linearGradient(
                    Gradient(stops: [
                        .init(color: haze, location: 0),
                        .init(color: haze.opacity(0.92), location: 0.4),
                        .init(color: haze.opacity(0.001), location: 1),
                    ]),
                    startPoint: .zero, endPoint: CGPoint(x: 400, y: 0)
                ))
        }
        .accessibilityHidden(true)
    }
}

private struct Home: View {
    let state: Snapshot
    let send: (String) -> Void

    private var banner: some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(state.paused ? "Glide is paused" : state.live ? "Live voice is on" : "Glide is running")
                .font(.system(size: 21, weight: .semibold, design: .rounded))
            Text(
                state.paused
                    ? "Resume to use Glide again."
                    : state.live ? "Audio and screenshots go to Google." : "Press ⌃ ⌥ Space to open Glide."
            )
            .foregroundStyle(Color(0x585369))
            .fixedSize(horizontal: false, vertical: true)
            Button {
                send(state.paused ? "resume" : "pause")
            } label: {
                Label(
                    state.paused ? "Resume" : "Pause", systemImage: state.paused ? "play.fill" : "pause.fill"
                )
                .font(.system(size: 12, weight: .medium))
                .padding(.horizontal, 12)
                .frame(height: 27)
                .background(.white.opacity(0.83), in: Capsule())
            }
            .buttonStyle(.plain)
            .padding(.top, 7)
        }
        .padding(.leading, 21)
        .padding(.vertical, 15)
        .frame(maxWidth: .infinity, minHeight: 126, alignment: .leading)
        .background(Morning())
        .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
    }

    private func row(_ check: Snapshot.Check) -> some View {
        let issue = check.state == "bad"
        let ready = check.state == "good"
        return HStack(spacing: 11) {
            Image(
                systemName: issue
                    ? "exclamationmark.triangle.fill" : ready ? "checkmark.circle.fill" : "minus.circle"
            )
            .font(.system(size: 15))
            .foregroundStyle(issue ? Color(0xbb681e) : ready ? Color(0x39826e) : Color(0xa39fb0))
            .frame(width: 18)
            .accessibilityLabel(issue ? "Needs attention" : ready ? "Ready" : "Off")
            Text(check.name)
                .fontWeight(.medium)
                .frame(width: 117, alignment: .leading)
                .fixedSize(horizontal: false, vertical: true)
            Text(check.detail)
                .foregroundStyle(Color.muted)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
            if !check.fix.isEmpty {
                Button {
                    send(check.go)
                } label: {
                    Text(check.fix)
                        .font(.system(size: 12, weight: .medium))
                        .foregroundStyle(issue ? .white : Color.iris)
                        .padding(.horizontal, 11)
                        .frame(minHeight: 26)
                        .background(
                            issue ? Color.iris : Color(0xf2effa), in: RoundedRectangle(cornerRadius: 8))
                }
                .buttonStyle(.plain)
                .fixedSize()
                .accessibilityLabel("\(check.fix) \(check.name)")
            }
        }
        .padding(.vertical, 7)
        .frame(minHeight: 43)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                banner
                HStack {
                    Text(state.summary).fontWeight(.semibold)
                    Spacer()
                    Button {
                        send("recheck")
                    } label: {
                        Label("Check again", systemImage: "arrow.clockwise")
                            .foregroundStyle(Color.iris)
                    }
                    .buttonStyle(.plain)
                    .disabled(state.checks == nil)
                }
                .padding(.horizontal, 3)
                .frame(height: 47)
                if let checks = state.checks {
                    VStack(spacing: 0) {
                        ForEach(checks, id: \.name) { check in
                            if check.name != checks.first?.name {
                                Color.rule.frame(height: 1).padding(.leading, 29)
                            }
                            row(check)
                        }
                    }
                    .padding(.horizontal, 15)
                    .background(.white, in: RoundedRectangle(cornerRadius: 15))
                    .overlay(RoundedRectangle(cornerRadius: 15).strokeBorder(Color.rule))
                }
                Text("Closing this window leaves Glide running.")
                    .font(.system(size: 12))
                    .foregroundStyle(Color.muted)
                    .padding(.leading, 3)
                    .padding(.vertical, 13)
            }
            .padding(.horizontal, 3)
            .padding(.top, 4)
        }
        .background(Color(0xfcfbfa))
        .foregroundStyle(Color.ink)
        .font(.system(size: 13))
        .environment(\.colorScheme, .light)
    }
}

/// PyObjC owns the returned view. Send only action names back to Qt on the main thread.
@objc(GlideHomeFactory)
final class HomeFactory: NSObject {
    @MainActor @objc static func home(_ json: String, target: NSObject) -> NSView? {
        guard let state = try? JSONDecoder().decode(Snapshot.self, from: Data(json.utf8)) else {
            return nil
        }
        let host = NSHostingView(
            rootView: Home(state: state) { action in
                target.perform(NSSelectorFromString("glideAction:"), with: action)
            })
        host.sizingOptions = []
        host.autoresizingMask = [.width, .height]
        return host
    }
}
