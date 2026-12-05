import QtQuick
import ".."

// A progress bar filled with diagonal stripes, like the LOADING bars of a HUD.
Item {
    id: root
    property real value: 0
    property color color: Theme.accent
    property color track: Theme.line
    implicitHeight: 8
    implicitWidth: 120
    Accessible.role: Accessible.ProgressBar
    Accessible.name: Math.round(root.value * 100) + "%"

    Rectangle {
        anchors.fill: parent
        color: root.track
    }

    Canvas {
        id: fill
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: Math.round(Math.max(0, Math.min(1, root.value)) * root.width)
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            if (width <= 0)
                return
            ctx.strokeStyle = root.color
            ctx.lineWidth = Math.max(2, height * 0.34)
            ctx.beginPath()
            for (let x = -height; x < width + height; x += Math.max(5, height * 0.9)) {
                ctx.moveTo(x, height)
                ctx.lineTo(x + height, 0)
            }
            ctx.stroke()
        }
        Connections {
            target: root
            function onColorChanged() { fill.requestPaint() }
        }
    }
}
