import QtQuick
import QtQuick.Controls
import ".."

Control {
    id: control
    property string text: ""
    property bool selected: false
    signal clicked()

    implicitHeight: 32
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.role: Accessible.Button
    Accessible.name: text

    contentItem: Text {
        text: control.text
        leftPadding: 10
        color: control.selected ? Theme.accent : Theme.inkSoft
        font.family: Theme.family
        font.pixelSize: 14
        font.weight: control.selected ? Font.DemiBold : Font.Normal
        verticalAlignment: Text.AlignVCenter
        opacity: control.enabled ? 1 : 0.35
    }
    background: Rectangle {
        color: mouse.containsMouse && control.enabled && !control.selected ? Theme.hover : "transparent"
        // The selected row fades from the selection tint to nothing, like a HUD readout.
        Rectangle {
            anchors.fill: parent
            visible: control.selected
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: Theme.selection }
                GradientStop { position: 1.0; color: Qt.alpha(Theme.selection, 0) }
            }
        }
        Rectangle {
            width: 2
            height: parent.height
            color: control.selected ? Theme.accent : "transparent"
        }
        border.width: control.activeFocus ? 1 : 0
        border.color: Theme.lineDark
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        enabled: control.enabled
        onClicked: {
            control.forceActiveFocus()
            control.clicked()
        }
    }
    Keys.onReturnPressed: control.clicked()
    Keys.onEnterPressed: control.clicked()
    Keys.onSpacePressed: control.clicked()
}
