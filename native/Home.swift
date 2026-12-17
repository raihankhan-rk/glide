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
    let listening: Bool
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

    fileprivate static let ink = Color(0xf9f5f4)
    fileprivate static let muted = Color(0xbcb6c5)
    fileprivate static let peach = Color(0xffbd99)
    fileprivate static let lilac = Color(0xd4befc)
    fileprivate static let seafoam = Color(0x95dcbe)
    fileprivate static let rule = Color.white.opacity(0.08)
}

/// Keep the desktop pattern and flight trail separate from the animated face.
private struct Sky: View {
    var body: some View {
        Canvas { context, size in
            let center = size.width / 2
            let bounds = Path(CGRect(origin: .zero, size: size))
            context.fill(
                bounds,
                with: .radialGradient(
                    Gradient(colors: [Color(0x594052), Color(0x332c40), Color(0x232129)]),
                    center: CGPoint(x: center, y: 34), startRadius: 0, endRadius: 246
                ))
            var dots = Path()
            for y in stride(from: CGFloat(10), to: size.height, by: 16) {
                for x in stride(from: center.truncatingRemainder(dividingBy: 16), to: size.width, by: 16) {
                    dots.addEllipse(in: CGRect(x: x, y: y, width: 1.6, height: 1.6))
                }
            }
            context.fill(dots, with: .color(Color.lilac.opacity(0.16)))

            context.translateBy(x: center, y: 0)
            var trail = Path()
            trail.move(to: CGPoint(x: -center, y: 112))
            trail.addCurve(
                to: CGPoint(x: -134, y: 70), control1: CGPoint(x: -200, y: 110),
                control2: CGPoint(x: -151, y: 39))
            trail.addCurve(
                to: CGPoint(x: -166, y: 78), control1: CGPoint(x: -116, y: 102),
                control2: CGPoint(x: -179, y: 100))
            trail.addCurve(
                to: CGPoint(x: -32, y: 47), control1: CGPoint(x: -143, y: 39),
                control2: CGPoint(x: -92, y: 93))
            context.stroke(
                trail, with: .color(Color.lilac.opacity(0.48)),
                style: StrokeStyle(lineWidth: 1.4, lineCap: .round, dash: [3, 5]))
        }
        .accessibilityHidden(true)
    }
}

private struct Glider: View {
    let paused: Bool
    let live: Bool
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var blinking = false
    @State private var hovering = false

    /// A folded wing, drawn on a 120 × 72 point artboard.
    private var wings: some View {
        ZStack {
            Path { path in
                path.move(to: CGPoint(x: 5, y: 19))
                path.addLine(to: CGPoint(x: 115, y: 19))
                path.addQuadCurve(to: CGPoint(x: 87, y: 61), control: CGPoint(x: 87, y: 46))
                path.addQuadCurve(to: CGPoint(x: 33, y: 61), control: CGPoint(x: 60, y: 41))
                path.addQuadCurve(to: CGPoint(x: 5, y: 19), control: CGPoint(x: 33, y: 46))
            }
            .fill(LinearGradient(colors: [.lilac, Color(0x9871c2)], startPoint: .top, endPoint: .bottom))
            Path { path in
                path.move(to: CGPoint(x: 60, y: 8))
                path.addCurve(
                    to: CGPoint(x: 7, y: 14), control1: CGPoint(x: 38, y: 8),
                    control2: CGPoint(x: 34, y: 22))
                path.addQuadCurve(to: CGPoint(x: 4, y: 22), control: CGPoint(x: -2, y: 11))
                path.addCurve(
                    to: CGPoint(x: 60, y: 64), control1: CGPoint(x: 21, y: 47),
                    control2: CGPoint(x: 36, y: 64))
                path.addCurve(
                    to: CGPoint(x: 116, y: 22), control1: CGPoint(x: 84, y: 64),
                    control2: CGPoint(x: 99, y: 47))
                path.addQuadCurve(to: CGPoint(x: 113, y: 14), control: CGPoint(x: 122, y: 11))
                path.addCurve(
                    to: CGPoint(x: 60, y: 8), control1: CGPoint(x: 86, y: 22),
                    control2: CGPoint(x: 82, y: 8))
            }
            .fill(
                LinearGradient(
                    colors: [Color(0xfff8e7), Color(0xffd6b6), .peach],
                    startPoint: .top, endPoint: .bottom))
        }
        .shadow(color: .black.opacity(0.22), radius: 5, y: 5)
    }

    private var face: some View {
        ZStack {
            ForEach([-1, 1], id: \.self) { side in
                Ellipse()
                    .fill(Color(0xff927e).opacity(0.74))
                    .frame(width: 10, height: 5)
                    .offset(x: CGFloat(side) * 21, y: 7)
                Capsule()
                    .frame(width: 7, height: 14)
                    .scaleEffect(x: 1, y: paused || blinking ? 0.18 : 1)
                    .offset(x: CGFloat(side) * 13, y: -1)
            }
            if live && !paused {
                Ellipse().frame(width: 6, height: 8).offset(y: 6)
            } else {
                Path { mouth in
                    mouth.move(to: CGPoint(x: 56, y: 41))
                    mouth.addQuadCurve(
                        to: CGPoint(x: 64, y: 41), control: CGPoint(x: 60, y: paused ? 41 : 47))
                }
                .stroke(style: StrokeStyle(lineWidth: 2.4, lineCap: .round))
            }
        }
        .foregroundStyle(Color(0x352435))
    }

    var body: some View {
        ZStack {
            wings
            face
                .offset(y: hovering && !paused ? -3 : 0)
            Image(systemName: paused ? "zzz" : "sparkle")
                .font(.system(size: 17, weight: .bold))
                .foregroundStyle(Color.lilac)
                .offset(x: 77, y: -13)
            if !paused {
                Image(systemName: "sparkle")
                    .font(.system(size: 10))
                    .foregroundStyle(Color.peach)
                    .offset(x: 90, y: 4)
            }
        }
        .frame(width: 120, height: 72)
        .rotationEffect(.degrees(paused ? 6 : hovering ? 4 : -6))
        .offset(y: hovering && !paused ? -4 : 0)
        .animation(reduceMotion ? nil : .spring(response: 0.4, dampingFraction: 0.6), value: hovering)
        .contentShape(Rectangle())
        .onHover { hovering = $0 }
        .accessibilityHidden(true)
        .task(id: reduceMotion) {
            blinking = false
            guard !paused, !reduceMotion else { return }
            // Wake only for a blink, never on every frame while Home is idle.
            while !Task.isCancelled {
                do {
                    try await Task.sleep(nanoseconds: 4_800_000_000)
                    withAnimation(.easeIn(duration: 0.08)) { blinking = true }
                    try await Task.sleep(nanoseconds: 120_000_000)
                    withAnimation(.easeOut(duration: 0.1)) { blinking = false }
                } catch {
                    return
                }
            }
        }
    }
}

private struct Home: View {
    let state: Snapshot
    let send: (String) -> Void

    private var status: some View {
        HStack(spacing: 7) {
            Circle()
                .fill(state.paused ? Color.muted : state.live ? Color.peach : Color.seafoam)
                .frame(width: 7, height: 7)
            Text(state.paused ? "Paused" : state.live ? "Live voice" : state.listening ? "Listening" : "Running")
                .font(.system(size: 12, weight: .medium))
            Spacer()
            Button {
                send(state.paused ? "resume" : "pause")
            } label: {
                Label(state.paused ? "Resume" : "Pause", systemImage: state.paused ? "play.fill" : "pause.fill")
                    .font(.system(size: 12, weight: .medium))
                    .padding(.horizontal, 12)
                    .frame(height: 28)
                    .background(Color.white.opacity(0.08), in: Capsule())
                    .overlay(Capsule().strokeBorder(Color.rule))
            }
            .buttonStyle(.plain)
        }
        .padding(.leading, 19)
        .padding(.trailing, 14)
        .padding(.top, 13)
    }

    private func action(
        _ title: String, icon: String, keys: String, tint: Color, perform: @escaping () -> Void
    ) -> some View {
        Button(action: perform) {
            HStack(spacing: 7) {
                Image(systemName: icon)
                Text(title)
                Text(keys)
                    .font(.system(size: 11, weight: .medium))
                    .padding(.horizontal, 6)
                    .frame(height: 20)
                    .background(Color.black.opacity(0.09), in: RoundedRectangle(cornerRadius: 5))
                    .accessibilityHidden(true)
            }
            .font(.system(size: 14, weight: .semibold))
            .foregroundStyle(Color(0x2d2131))
            .padding(.horizontal, 16)
            .frame(height: 38)
            .background(
                LinearGradient(colors: [tint, tint.opacity(0.88)], startPoint: .top, endPoint: .bottom),
                in: Capsule())
            .overlay(Capsule().strokeBorder(Color.white.opacity(0.3)))
        }
        .buttonStyle(.plain)
    }

    private var banner: some View {
        VStack(spacing: 0) {
            Glider(paused: state.paused, live: state.listening)
            if state.paused {
                Text("Glide is paused")
            } else if state.listening {
                Text("I’m listening.")
                if state.live {
                    Text("Audio and screenshots go to Google.")
                        .font(.system(size: 13))
                        .foregroundStyle(Color.ink)
                        .padding(.top, 3)
                }
            } else {
                Text("Hey, I’m ") + Text("Glide.").foregroundColor(.peach)
            }
            HStack(spacing: 10) {
                action(
                    state.listening ? "Stop" : "Talk", icon: state.listening ? "stop.fill" : "waveform",
                    keys: "⌃ ⌥ Space", tint: .peach
                ) { send("talk") }
                .help("Control + Option + Space")
                action("Type", icon: "keyboard", keys: "⌃ ⌥ ⇧ Space", tint: .lilac) { send("type") }
                    .help("Control + Option + Shift + Space")
            }
            .padding(.top, 14)
        }
        .font(.system(size: 26, weight: .semibold, design: .rounded))
        .padding(.top, 12)
        .padding(.bottom, 19)
        .frame(maxWidth: .infinity)
        .overlay(alignment: .top) { status }
        .background(Sky())
        .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 20, style: .continuous).strokeBorder(Color.rule))
    }

    private func row(_ check: Snapshot.Check) -> some View {
        let issue = check.state == "bad"
        let ready = check.state == "good"
        return HStack(spacing: 10) {
            Image(
                systemName: issue
                    ? "exclamationmark.triangle.fill" : ready ? "checkmark.circle.fill" : "minus.circle"
            )
            .font(.system(size: 15))
            .foregroundStyle(issue ? Color.peach : ready ? Color.seafoam : Color.muted)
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
                        .foregroundStyle(issue ? Color(0x30212c) : Color.lilac)
                        .padding(.horizontal, 11)
                        .frame(minHeight: 25)
                        .background(
                            issue ? Color.peach : Color.lilac.opacity(0.1),
                            in: RoundedRectangle(cornerRadius: 8))
                }
                .buttonStyle(.plain)
                .fixedSize()
                .accessibilityLabel("\(check.fix) \(check.name)")
            }
        }
        .padding(.vertical, 6)
        .frame(minHeight: 37)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                banner
                HStack {
                    Text(state.summary)
                        .font(.system(size: 14, weight: .semibold))
                    Spacer()
                    Button {
                        send("recheck")
                    } label: {
                        Label("Check again", systemImage: "arrow.clockwise")
                            .foregroundStyle(Color.lilac)
                    }
                    .buttonStyle(.plain)
                    .disabled(state.checks == nil)
                }
                .padding(.horizontal, 3)
                .frame(minHeight: 45)
                if let checks = state.checks {
                    VStack(spacing: 0) {
                        ForEach(checks, id: \.name) { check in
                            if check.name != checks.first?.name {
                                Color.rule.frame(height: 1).padding(.leading, 28)
                            }
                            row(check)
                        }
                    }
                    .padding(.horizontal, 14)
                    .background(Color(0x212026), in: RoundedRectangle(cornerRadius: 15))
                    .overlay(RoundedRectangle(cornerRadius: 15).strokeBorder(Color.rule))
                }
                Text("Closing this window leaves Glide running.")
                    .font(.system(size: 12))
                    .foregroundStyle(Color.muted)
                    .padding(.leading, 3)
                    .padding(.vertical, 10)
            }
            .padding(.horizontal, 3)
            .padding(.top, 4)
        }
        .background(Color(0x18171c))
        .foregroundStyle(Color.ink)
        .font(.system(size: 13))
        .environment(\.colorScheme, .dark)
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
