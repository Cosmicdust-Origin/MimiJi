pragma ComponentBehavior: Bound
import QtQuick
import ".."

// A row of bars that moves while a job is running. It is an activity indicator only; the
// heights do not carry data. While `running` is false the bars rest at a low line.
Item {
    id: root
    property bool running: true
    readonly property int bars: Math.max(8, Math.floor(width / 7))
    property var levels: []
    property real phase: 0
    implicitHeight: 64
    implicitWidth: 240
    Accessible.ignored: true

    Timer {
        interval: 280
        repeat: true
        running: root.running && root.visible
        triggeredOnStart: true
        onTriggered: {
            root.phase += 0.35
            const next = []
            for (let i = 0; i < root.bars; ++i) {
                const envelope = Math.abs(Math.sin(i * 0.19 + root.phase * 0.4)) * 0.6
                               + Math.abs(Math.sin(i * 0.07 + root.phase * 0.2)) * 0.4
                next.push(Math.max(0.07, envelope * (0.55 + Math.random() * 0.45)))
            }
            root.levels = next
        }
    }

    Repeater {
        model: root.bars
        delegate: Rectangle {
            id: bar
            required property int index
            readonly property real level: root.running && root.levels.length > index ? root.levels[index] : 0.06
            x: index * (root.width / root.bars)
            width: 3
            height: Math.max(3, level * root.height)
            anchors.verticalCenter: parent.verticalCenter
            radius: 1
            color: root.running ? Theme.accent : Theme.lineDark
            Behavior on height { NumberAnimation { duration: 250; easing.type: Easing.Linear } }
        }
    }
}
