pragma Singleton
import QtQuick

// All colors live here. Components must not hard-code colors so that the light and
// dark themes stay consistent. `dark` is bound to bridge.darkMode in Main.qml.
//
// The dark theme is a blue HUD: a near-black navy canvas with one cyan accent. Body text
// keeps its contrast (ink 16:1, inkSoft 8:1, inkFaint 5.5:1 on the page); the accent is used
// for state (selection, progress, focus, primary action), never for long text.
QtObject {
    property bool dark: true

    readonly property color canvas: dark ? "#03070d" : "#eeede9"
    readonly property color paper: dark ? "#03070d" : "#fbfbf9"
    readonly property color paperDeep: dark ? "#08121e" : "#f5f4f0"
    readonly property color rail: dark ? "#040a12" : "#f7f6f3"
    readonly property color hover: dark ? "#0e2236" : "#efeee9"
    readonly property color selection: dark ? "#10294a" : "#e4e2dc"

    readonly property color ink: dark ? "#d6eefc" : "#22211f"
    readonly property color inkSoft: dark ? "#86aec6" : "#5f5d58"
    readonly property color inkFaint: dark ? "#6a8fa8" : "#8a8882"

    readonly property color line: dark ? "#12304a" : "#dad8d2"
    readonly property color lineDark: dark ? "#1c5a8a" : "#bdbab3"

    readonly property color danger: dark ? "#ff5468" : "#a13e39"
    readonly property color dangerSoft: dark ? "#2a0d12" : "#f5eae8"
    readonly property color dangerLine: dark ? "#7a3340" : "#c9a5a1"

    // Accent: state and emphasis. Cyan on the dark canvas, a deeper blue on light paper so
    // that it keeps 4.5:1 there too.
    readonly property color accent: dark ? "#27c8ff" : "#0a6a9c"
    readonly property color accentDim: dark ? "#1488b8" : "#5f9cbc"
    readonly property color accentGlow: dark ? "#5927c8ff" : "#000a6a9c"
    readonly property color onAccent: dark ? "#021521" : "#ffffff"

    // Primary action: a solid cyan block on the dark canvas; on light paper a pale,
    // low-saturation sage tint with dark text (contrast 12:1) instead of a dark block.
    readonly property color primary: dark ? "#27c8ff" : "#d8e1de"
    readonly property color primaryHover: dark ? "#6fdcff" : "#cbd6d2"
    readonly property color primaryBorder: dark ? "#27c8ff" : "#9fb0ab"
    readonly property color onPrimary: dark ? "#021521" : "#1c2321"

    // Toast notification surface.
    readonly property color notice: dark ? "#0e2236" : "#22211f"
    readonly property color onNotice: dark ? "#d6eefc" : "#ffffff"
    readonly property color noticeLine: dark ? "#27c8ff" : "#22211f"

    readonly property string family: "Malgun Gothic"
    // Numbers, codes, timestamps and small labels. Cascadia Mono ships with Windows 11;
    // Qt falls back to the default font where it is missing.
    readonly property string mono: "Cascadia Mono"
}
