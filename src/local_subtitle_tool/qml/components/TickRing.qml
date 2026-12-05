pragma ComponentBehavior: Bound
import QtQuick
import ".."

// A ring of tick marks that lights up clockwise as `value` (0..1) grows. The number or
// text goes in as a child and is centered.
Item {
    id: root
    property real value: 0
    property int ticks: 72
    property real ringRadius: Math.min(width, height) / 2 - 8
    default property alias content: center.data
    implicitWidth: 200
    implicitHeight: 200
    Accessible.role: Accessible.ProgressBar
    Accessible.name: Math.round(root.value * 100) + "%"

    Rectangle {
        anchors.centerIn: parent
        width: (root.ringRadius - 18) * 2
        height: width
        radius: width / 2
        color: "transparent"
        border.width: 1
        border.color: Theme.line
    }

    Repeater {
        model: root.ticks
        delegate: Item {
            id: tick
            required property int index
            readonly property bool lit: (index + 1) / root.ticks <= root.value + 0.0001
            readonly property bool major: index % 6 === 0
            x: root.width / 2
            y: root.height / 2
            width: 0
            height: 0
            rotation: index * 360 / root.ticks

            // Soft halo behind a lit tick.
            Rectangle {
                visible: tick.lit
                x: -3
                y: -root.ringRadius
                width: 6
                height: tick.major ? 14 : 8
                radius: 3
                color: Theme.accentGlow
            }
            Rectangle {
                x: tick.lit ? -1.2 : -0.7
                y: -root.ringRadius
                width: tick.lit ? 2.4 : 1.4
                height: tick.major ? 14 : 8
                color: tick.lit ? Theme.accent : Theme.lineDark
            }
        }
    }

    Item {
        id: center
        anchors.centerIn: parent
        width: (root.ringRadius - 22) * 2
        height: width
    }
}
