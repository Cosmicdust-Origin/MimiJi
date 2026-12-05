import QtQuick
import ".."

// Four corner brackets laid over the edges of the parent, like the frame of a HUD panel.
// It draws no fill and takes no input, so it can sit on top of any container.
Item {
    id: root
    property color color: Theme.accent
    property int size: 12
    property real thickness: 1
    anchors.fill: parent
    enabled: false

    // top left
    Rectangle { x: 0; y: 0; width: root.size; height: root.thickness; color: root.color }
    Rectangle { x: 0; y: 0; width: root.thickness; height: root.size; color: root.color }
    // top right
    Rectangle { x: root.width - root.size; y: 0; width: root.size; height: root.thickness; color: root.color }
    Rectangle { x: root.width - root.thickness; y: 0; width: root.thickness; height: root.size; color: root.color }
    // bottom left
    Rectangle { x: 0; y: root.height - root.thickness; width: root.size; height: root.thickness; color: root.color }
    Rectangle { x: 0; y: root.height - root.size; width: root.thickness; height: root.size; color: root.color }
    // bottom right
    Rectangle { x: root.width - root.size; y: root.height - root.thickness; width: root.size; height: root.thickness; color: root.color }
    Rectangle { x: root.width - root.thickness; y: root.height - root.size; width: root.thickness; height: root.size; color: root.color }
}
