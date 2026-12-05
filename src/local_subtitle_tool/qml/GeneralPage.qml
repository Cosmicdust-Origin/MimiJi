// qmllint disable unqualified
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."
import "components"

Item {
    id: root
    objectName: "generalPage"

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        PageHeader {
            Layout.fillWidth: true
            eyebrow: "General"
            title: bridge.tr("일반 설정", bridge.uiLanguage)
            description: bridge.tr("화면 모양처럼 작업 결과에 영향을 주지 않는 설정입니다. 바꾸면 바로 적용되고 저장됩니다.", bridge.uiLanguage)
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.rightMargin: 30
                contentWidth: availableWidth
                clip: true

                ColumnLayout {
                    width: parent.width
                    spacing: 0

                    Text { text: bridge.tr("화면 테마", bridge.uiLanguage); color: Theme.ink; font.family: Theme.family; font.pixelSize: 15; font.weight: Font.DemiBold; Layout.topMargin: 18 }
                    Text {
                        Layout.fillWidth: true
                        Layout.topMargin: 2
                        text: bridge.tr("틀은 같고 색만 바뀝니다. 위쪽의 라이트·다크 버튼은 마지막에 쓴 밝은 테마와 어두운 테마 사이를 오갑니다.", bridge.uiLanguage)
                        color: Theme.inkFaint
                        font.family: Theme.family
                        font.pixelSize: 11
                        wrapMode: Text.Wrap
                    }

                    Flow {
                        id: themeFlow
                        objectName: "themeFlow"
                        Layout.fillWidth: true
                        Layout.topMargin: 16
                        Layout.bottomMargin: 24
                        spacing: 16

                        Repeater {
                            model: Theme.order
                            delegate: Item {
                                id: card
                                required property string modelData
                                readonly property var preview: Theme.themes[modelData]
                                readonly property bool current: bridge.theme === modelData
                                objectName: "themeCard_" + modelData
                                width: 196
                                height: 138
                                activeFocusOnTab: true
                                Accessible.role: Accessible.RadioButton
                                Accessible.name: bridge.tr(card.preview.label, bridge.uiLanguage)
                                Accessible.checked: card.current
                                Keys.onReturnPressed: bridge.theme = card.modelData
                                Keys.onEnterPressed: bridge.theme = card.modelData
                                Keys.onSpacePressed: bridge.theme = card.modelData

                                Rectangle {
                                    anchors.fill: parent
                                    color: cardMouse.containsMouse ? Theme.hover : Theme.paperDeep
                                    border.width: card.current || card.activeFocus ? 2 : 1
                                    border.color: card.current ? Theme.accent : (card.activeFocus ? Theme.accentDim : Theme.lineDark)
                                    radius: Theme.radius
                                }

                                // A miniature of the window in that theme.
                                Rectangle {
                                    x: 10
                                    y: 10
                                    width: parent.width - 20
                                    height: 76
                                    color: card.preview.paper
                                    border.width: 1
                                    border.color: card.preview.lineDark
                                    clip: true
                                    Rectangle { anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 26; color: card.preview.rail }
                                    Rectangle { x: 26; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 1; color: card.preview.line }
                                    Rectangle { x: 5; y: 10; width: 16; height: 3; color: card.preview.accent }
                                    Rectangle { x: 5; y: 20; width: 14; height: 2; color: card.preview.inkSoft }
                                    Rectangle { x: 5; y: 27; width: 12; height: 2; color: card.preview.inkFaint }
                                    Rectangle { x: 38; y: 10; width: 50; height: 4; color: card.preview.ink }
                                    Rectangle { x: 38; y: 20; width: 78; height: 2; color: card.preview.inkSoft }
                                    Rectangle { x: 38; y: 32; width: parent.width - 52; height: 5; color: card.preview.line
                                        Rectangle { width: parent.width * 0.62; height: parent.height; color: card.preview.accent }
                                    }
                                    Rectangle { x: 38; y: 48; width: 34; height: 14; radius: card.preview.radius; color: card.preview.primary }
                                    Rectangle { x: 78; y: 48; width: 34; height: 14; radius: card.preview.radius; color: "transparent"; border.width: 1; border.color: card.preview.lineDark }
                                }

                                RowLayout {
                                    x: 12
                                    y: 96
                                    width: parent.width - 24
                                    spacing: 8
                                    Text {
                                        Layout.fillWidth: true
                                        text: bridge.tr(card.preview.label, bridge.uiLanguage)
                                        color: Theme.ink
                                        font.family: Theme.family
                                        font.pixelSize: 14
                                        font.weight: card.current ? Font.DemiBold : Font.Normal
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        text: card.current ? bridge.tr("사용 중", bridge.uiLanguage) : ""
                                        color: Theme.accent
                                        font.family: Theme.family
                                        font.pixelSize: 11
                                        font.weight: Font.DemiBold
                                    }
                                }
                                Text {
                                    x: 12
                                    y: 117
                                    text: card.preview.dark ? bridge.tr("어두운 테마", bridge.uiLanguage) : bridge.tr("밝은 테마", bridge.uiLanguage)
                                    color: Theme.inkFaint
                                    font.family: Theme.family
                                    font.pixelSize: 11
                                }

                                MouseArea {
                                    id: cardMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        card.forceActiveFocus()
                                        bridge.theme = card.modelData
                                    }
                                }
                            }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.lineDark }
                    Item { Layout.fillHeight: true; Layout.minimumHeight: 30 }
                }
            }

            Rectangle { Layout.fillHeight: true; Layout.preferredWidth: 1; color: Theme.line }

            Text {
                Layout.preferredWidth: 250
                Layout.fillHeight: true
                Layout.leftMargin: 28
                Layout.topMargin: 22
                text: bridge.tr("일반 설정은 작업 중에도 바꿀 수 있고, 작업 결과나 체크포인트에는 영향을 주지 않습니다.\n\n밝은 테마는 글자 대비를 따로 확인해 두었습니다. 어두운 테마는 배경 격자가 오른쪽 위에만 옅게 보입니다.", bridge.uiLanguage)
                color: Theme.inkSoft
                font.family: Theme.family
                font.pixelSize: 12
                wrapMode: Text.Wrap
                lineHeight: 1.2
            }
        }

        FooterBar {
            Layout.fillWidth: true
            title: bridge.tr("화면 설정은 바꾸는 즉시 저장됩니다.", bridge.uiLanguage)
            detail: bridge.tr("이 컴퓨터의 사용자 프로필에 저장되며 다음 실행에도 유지됩니다.", bridge.uiLanguage)
        }
    }
}
