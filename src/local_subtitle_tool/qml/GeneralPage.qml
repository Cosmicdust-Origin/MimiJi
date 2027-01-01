// qmllint disable unqualified
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."
import "components"

Item {
    id: page
    readonly property bool narrow: width < 980
    objectName: "generalPage"

    component SettingLabel: ColumnLayout {
        property string title: ""
        property string detail: ""
        spacing: 3
        Text { text: parent.title; color: Theme.ink; font.family: Theme.family; font.pixelSize: 13; font.weight: Font.DemiBold }
        Text { text: parent.detail; color: Theme.inkFaint; font.family: Theme.family; font.pixelSize: 11; wrapMode: Text.Wrap; Layout.fillWidth: true }
    }

    component SectionTitle: Text {
        color: Theme.ink
        font.family: Theme.family
        font.pixelSize: 15
        font.weight: Font.DemiBold
        Layout.topMargin: 22
    }

    readonly property var copyModes: ["off", "plain", "tagged"]

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        PageHeader {
            Layout.fillWidth: true
            eyebrow: "General"
            title: bridge.tr("일반 설정", bridge.uiLanguage)
            description: bridge.tr("화면 모양, 알림, 저장 위치처럼 번역 품질과 무관한 설정입니다. 바꾸면 바로 적용되고 저장됩니다.", bridge.uiLanguage)
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.rightMargin: page.narrow ? 0 : 30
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

                    SectionTitle { text: bridge.tr("작업이 끝난 뒤", bridge.uiLanguage) }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.minimumHeight: 58
                        SettingLabel {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 320
                            title: bridge.tr("영상 옆에 자막 복사", bridge.uiLanguage)
                            detail: bridge.tr("검증을 통과한 최종 자막을 영상이 있는 폴더에 같은 이름으로 복사해, 재생기가 자막을 바로 찾게 합니다. 직접 만든 같은 이름의 파일은 덮어쓰지 않습니다.", bridge.uiLanguage)
                        }
                        ChoiceBox {
                            objectName: "copySubtitleChoice"
                            Layout.preferredWidth: 250
                            model: [bridge.tr("복사 안 함 (기본)", bridge.uiLanguage), bridge.tr("영상이름.srt", bridge.uiLanguage), bridge.tr("영상이름.언어코드.srt", bridge.uiLanguage)]
                            currentIndex: Math.max(0, page.copyModes.indexOf(bridge.copySubtitleMode))
                            onActivated: bridge.copySubtitleMode = page.copyModes[currentIndex]
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }

                    SectionTitle { text: bridge.tr("저장 위치", bridge.uiLanguage) }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.minimumHeight: 58
                        SettingLabel {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 280
                            title: bridge.tr("기본 출력 폴더", bridge.uiLanguage)
                            detail: bridge.tr("새 작업의 결과는 이 폴더 아래 작품 제목 폴더에 만듭니다. 비워 두면 영상 옆에 만듭니다. 새 작업 화면에서 직접 고른 폴더가 우선합니다.", bridge.uiLanguage)
                        }
                        Text {
                            objectName: "defaultOutputLabel"
                            Layout.preferredWidth: 200
                            text: bridge.defaultOutputDir ? bridge.defaultOutputDir : bridge.tr("영상 옆 (기본)", bridge.uiLanguage)
                            color: bridge.defaultOutputDir ? Theme.ink : Theme.inkSoft
                            font.family: Theme.mono
                            font.pixelSize: 12
                            elide: Text.ElideMiddle
                        }
                        AppButton { text: bridge.tr("폴더 선택", bridge.uiLanguage); kind: "quiet"; onClicked: bridge.chooseDefaultOutputDir() }
                        AppButton { text: bridge.tr("해제", bridge.uiLanguage); kind: "quiet"; visible: bridge.defaultOutputDir.length > 0; onClicked: bridge.clearDefaultOutputDir() }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }

                    SectionTitle { text: bridge.tr("알림", bridge.uiLanguage) }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.minimumHeight: 58
                        SettingLabel {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 320
                            title: bridge.tr("완료 알림음", bridge.uiLanguage)
                            detail: bridge.tr("작업이 끝나면 소리를 냅니다. 작업 큐는 모든 작업이 끝났을 때 한 번만 냅니다.", bridge.uiLanguage)
                        }
                        ChoiceBox {
                            objectName: "soundDoneChoice"
                            Layout.preferredWidth: 210
                            model: [bridge.tr("켬 (기본)", bridge.uiLanguage), bridge.tr("끔", bridge.uiLanguage)]
                            currentIndex: bridge.soundDone ? 0 : 1
                            onActivated: bridge.soundDone = currentIndex === 0
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.minimumHeight: 58
                        SettingLabel {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 320
                            title: bridge.tr("확인이 필요할 때 알림음", bridge.uiLanguage)
                            detail: bridge.tr("번역 검토나 중단처럼 사람이 확인해야 작업이 이어질 때 다른 소리를 냅니다. 자리를 비우고 큐를 돌릴 때 유용합니다.", bridge.uiLanguage)
                        }
                        ChoiceBox {
                            objectName: "soundAttentionChoice"
                            Layout.preferredWidth: 210
                            model: [bridge.tr("끔 (기본)", bridge.uiLanguage), bridge.tr("켬", bridge.uiLanguage)]
                            currentIndex: bridge.soundAttention ? 1 : 0
                            onActivated: bridge.soundAttention = currentIndex === 1
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }

                    SectionTitle { text: bridge.tr("작업 기록", bridge.uiLanguage) }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.minimumHeight: 58
                        SettingLabel {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 320
                            title: bridge.tr("끝난 작업 자동 정리", bridge.uiLanguage)
                            detail: bridge.tr("앱을 열 때, 끝난 지 오래된 작업을 작업 기록과 큐 목록에서 지웁니다. 자막과 작업 폴더의 파일은 지우지 않습니다.", bridge.uiLanguage)
                        }
                        ChoiceBox {
                            objectName: "autoClearChoice"
                            Layout.preferredWidth: 210
                            model: [bridge.tr("정리 안 함 (기본)", bridge.uiLanguage), bridge.tr("7일 후", bridge.uiLanguage), bridge.tr("30일 후", bridge.uiLanguage), bridge.tr("90일 후", bridge.uiLanguage)]
                            currentIndex: Math.max(0, bridge.autoClearOptions.indexOf(bridge.autoClearDays))
                            onActivated: bridge.autoClearDays = bridge.autoClearOptions[currentIndex]
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }

                    SectionTitle { text: bridge.tr("데이터와 로그", bridge.uiLanguage) }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.minimumHeight: 66
                        SettingLabel {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 280
                            title: bridge.tr("문제가 생겼을 때", bridge.uiLanguage)
                            detail: bridge.tr("진단 정보는 로그와 환경 진단 결과를 압축 파일 하나로 묶습니다. Windows 사용자 폴더는 %USERPROFILE%로 바꾸지만, 영상 파일 이름은 남을 수 있습니다.", bridge.uiLanguage)
                        }
                        AppButton { text: bridge.tr("데이터 폴더", bridge.uiLanguage); kind: "quiet"; onClicked: bridge.openDataFolder() }
                        AppButton { text: bridge.tr("로그 폴더", bridge.uiLanguage); kind: "quiet"; onClicked: bridge.openLogFolder() }
                        AppButton { objectName: "exportDiagnosticsButton"; text: bridge.tr("진단 정보 내보내기", bridge.uiLanguage); onClicked: bridge.exportDiagnostics() }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.lineDark }
                    Item { Layout.fillHeight: true; Layout.minimumHeight: 30 }
                }
            }

            Rectangle { visible: !page.narrow; Layout.fillHeight: true; Layout.preferredWidth: 1; color: Theme.line }

            Text {
                visible: !page.narrow
                Layout.preferredWidth: 250
                Layout.fillHeight: true
                Layout.leftMargin: 28
                Layout.topMargin: 22
                text: bridge.tr("일반 설정은 작업 중에도 바꿀 수 있고, 작업 결과나 체크포인트에는 영향을 주지 않습니다.\n\n영상 옆 복사와 기본 출력 폴더는 새로 끝나거나 새로 만드는 작업부터 적용됩니다.", bridge.uiLanguage)
                color: Theme.inkSoft
                font.family: Theme.family
                font.pixelSize: 12
                wrapMode: Text.Wrap
                lineHeight: 1.2
            }
        }

        FooterBar {
            Layout.fillWidth: true
            title: bridge.tr("일반 설정은 바꾸는 즉시 저장됩니다.", bridge.uiLanguage)
            detail: bridge.tr("이 컴퓨터의 사용자 프로필에 저장되며 다음 실행에도 유지됩니다.", bridge.uiLanguage)
        }
    }
}
