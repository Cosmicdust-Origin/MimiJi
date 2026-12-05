pragma Singleton
import QtQuick

// All colors live here. Components must not hard-code colors, so that every theme stays
// consistent. `name` is bound to bridge.theme in Main.qml.
//
// Every theme has the same frame (the HUD widgets, spacing, type); only these values change.
// Body text keeps its contrast in all of them (ink 7:1 or more; inkSoft, inkFaint and the
// accent 4.5:1 or more on paper, panels and the rail), and tests check it. The accent marks
// state (selection, progress, focus, primary action), never long text.
QtObject {
    id: root
    property string name: "hud-blue"

    readonly property var order: ["hud-blue", "matrix-green", "ivory", "pink", "white", "sage"]
    readonly property var themes: ({
        "hud-blue": {
            label: "블루 HUD",
            dark: true,
            gridOpacity: 0.28, radius: 2,
            canvas: "#03070d", paper: "#03070d", paperDeep: "#08121e", rail: "#040a12",
            hover: "#0e2236", selection: "#10294a", ink: "#d6eefc", inkSoft: "#86aec6",
            inkFaint: "#6a8fa8", line: "#12304a", lineDark: "#1c5a8a", danger: "#ff5468",
            dangerSoft: "#2a0d12", dangerLine: "#7a3340", accent: "#27c8ff", accentDim: "#1488b8",
            accentGlow: "#5927c8ff", onAccent: "#021521", primary: "#27c8ff", primaryHover: "#6fdcff",
            primaryBorder: "#27c8ff", onPrimary: "#021521", notice: "#0e2236", onNotice: "#d6eefc",
            noticeLine: "#27c8ff"
        },
        "matrix-green": {
            label: "매트릭스 그린",
            dark: true,
            gridOpacity: 0.28, radius: 2,
            canvas: "#030806", paper: "#030806", paperDeep: "#08130d", rail: "#040c08",
            hover: "#0e2217", selection: "#0f2a1b", ink: "#d4f7e0", inkSoft: "#86b39a",
            inkFaint: "#6a9078", line: "#12331f", lineDark: "#1d5a37", danger: "#ff5468",
            dangerSoft: "#2a0d12", dangerLine: "#7a3340", accent: "#00ff66", accentDim: "#00b347",
            accentGlow: "#5900ff66", onAccent: "#021a0b", primary: "#00ff66", primaryHover: "#5cff9a",
            primaryBorder: "#00ff66", onPrimary: "#021a0b", notice: "#0e2217", onNotice: "#d4f7e0",
            noticeLine: "#00ff66"
        },
        "ivory": {
            label: "아이보리",
            dark: false,
            gridOpacity: 0.35, radius: 3,
            canvas: "#ece5d2", paper: "#faf6ea", paperDeep: "#f2ecd9", rail: "#f4efe0",
            hover: "#ebe3cc", selection: "#e2d8bb", ink: "#2b2618", inkSoft: "#5a523b",
            inkFaint: "#736a4f", line: "#dcd3b8", lineDark: "#b9ad8a", danger: "#a8201a",
            dangerSoft: "#f7e4de", dangerLine: "#d4a59c", accent: "#7a5200", accentDim: "#b08a3c",
            accentGlow: "#337a5200", onAccent: "#fffaf0", primary: "#7a5200", primaryHover: "#94670a",
            primaryBorder: "#7a5200", onPrimary: "#fffaf0", notice: "#2b2618", onNotice: "#faf6ea",
            noticeLine: "#2b2618"
        },
        "pink": {
            label: "연핑크",
            dark: false,
            gridOpacity: 0.35, radius: 3,
            canvas: "#f7e1e8", paper: "#fff5f7", paperDeep: "#fceaef", rail: "#fdeff2",
            hover: "#f9dee6", selection: "#f3cfdb", ink: "#2d1a20", inkSoft: "#664651",
            inkFaint: "#80596a", line: "#efcdd7", lineDark: "#d6a0b2", danger: "#a8201a",
            dangerSoft: "#fbe3e0", dangerLine: "#d9a39d", accent: "#b0245a", accentDim: "#d46a93",
            accentGlow: "#33b0245a", onAccent: "#fff5f7", primary: "#b0245a", primaryHover: "#c93a71",
            primaryBorder: "#b0245a", onPrimary: "#fff5f7", notice: "#2d1a20", onNotice: "#fff5f7",
            noticeLine: "#2d1a20"
        },
        "white": {
            label: "화이트",
            dark: false,
            gridOpacity: 0.35, radius: 3,
            canvas: "#eaeef3", paper: "#ffffff", paperDeep: "#f4f6f9", rail: "#f7f9fb",
            hover: "#edf1f5", selection: "#dde6f0", ink: "#14181f", inkSoft: "#454f5d",
            inkFaint: "#5f6b7a", line: "#dde3ea", lineDark: "#b3bdca", danger: "#b3261e",
            dangerSoft: "#fbe9e7", dangerLine: "#e0a9a4", accent: "#1f5fbf", accentDim: "#6b9be0",
            accentGlow: "#331f5fbf", onAccent: "#ffffff", primary: "#1f5fbf", primaryHover: "#2c72db",
            primaryBorder: "#1f5fbf", onPrimary: "#ffffff", notice: "#14181f", onNotice: "#ffffff",
            noticeLine: "#14181f"
        },
        "sage": {
            label: "세이지 그린",
            dark: false,
            gridOpacity: 0.35, radius: 3,
            canvas: "#e1ede0", paper: "#f6faf5", paperDeep: "#ebf3e9", rail: "#eef5ec",
            hover: "#dfecdc", selection: "#cde2c9", ink: "#14241a", inkSoft: "#3d5445",
            inkFaint: "#587060", line: "#cfe0cb", lineDark: "#9cba99", danger: "#a8201a",
            dangerSoft: "#f7e6e2", dangerLine: "#d4a79f", accent: "#1b7a3a", accentDim: "#5aa874",
            accentGlow: "#331b7a3a", onAccent: "#f6faf5", primary: "#1b7a3a", primaryHover: "#23924a",
            primaryBorder: "#1b7a3a", onPrimary: "#f6faf5", notice: "#14241a", onNotice: "#f6faf5",
            noticeLine: "#14241a"
        }
    })
    readonly property var p: themes[name] !== undefined ? themes[name] : themes["hud-blue"]

    readonly property bool dark: root.p.dark
    readonly property real gridOpacity: root.p.gridOpacity
    readonly property real radius: root.p.radius

    readonly property color canvas: root.p.canvas
    readonly property color paper: root.p.paper
    readonly property color paperDeep: root.p.paperDeep
    readonly property color rail: root.p.rail
    readonly property color hover: root.p.hover
    readonly property color selection: root.p.selection
    readonly property color ink: root.p.ink
    readonly property color inkSoft: root.p.inkSoft
    readonly property color inkFaint: root.p.inkFaint
    readonly property color line: root.p.line
    readonly property color lineDark: root.p.lineDark
    readonly property color danger: root.p.danger
    readonly property color dangerSoft: root.p.dangerSoft
    readonly property color dangerLine: root.p.dangerLine
    readonly property color accent: root.p.accent
    readonly property color accentDim: root.p.accentDim
    readonly property color accentGlow: root.p.accentGlow
    readonly property color onAccent: root.p.onAccent
    readonly property color primary: root.p.primary
    readonly property color primaryHover: root.p.primaryHover
    readonly property color primaryBorder: root.p.primaryBorder
    readonly property color onPrimary: root.p.onPrimary
    readonly property color notice: root.p.notice
    readonly property color onNotice: root.p.onNotice
    readonly property color noticeLine: root.p.noticeLine

    readonly property string family: "Malgun Gothic"
    // Numbers, codes, timestamps and small labels. Cascadia Mono ships with Windows 11;
    // Qt falls back to the default font where it is missing.
    readonly property string mono: "Cascadia Mono"
}
