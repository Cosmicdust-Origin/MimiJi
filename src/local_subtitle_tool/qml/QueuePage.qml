// qmllint disable unqualified
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."
import "components"

Item {
    id: root

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        PageHeader {
            Layout.fillWidth: true
            eyebrow: "Serial queue"
            title: bridge.tr("작업 큐", bridge.uiLanguage)
            description: bridge.queueActive
                         ? bridge.tr("한 번에 하나씩 실행하며, 현재 작업이 완전히 끝난 뒤 다음 작업을 시작합니다.", bridge.uiLanguage)
                         : bridge.tr("각 작업은 별도 전사 파일과 번역 세션을 사용합니다.", bridge.uiLanguage)
            Text {
                text: bridge.queuePendingCount + " / " + bridge.queueCapacity
                color: Theme.inkFaint
                font.family: Theme.family
                font.pixelSize: 12
            }
            AppButton {
                text: bridge.tr("새 작업", bridge.uiLanguage)
                enabled: !bridge.busy && bridge.queueCanAdd
                onClicked: bridge.newJob()
            }
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: controlRow.implicitHeight + 24
            color: Theme.paperDeep
            border.color: Theme.line
            border.width: 1

            RowLayout {
                id: controlRow
                anchors.fill: parent
                anchors.margins: 12
                spacing: 10

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3
                    Text {
                        text: bridge.queueActive
                              ? bridge.tr("다음 작업 자동 시작이 켜져 있습니다.", bridge.uiLanguage)
                              : bridge.tr("작업 큐가 일시정지되어 있습니다.", bridge.uiLanguage)
                        color: Theme.ink
                        font.family: Theme.family
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    Text {
                        Layout.fillWidth: true
                        visible: Boolean(bridge.queuePausedReason)
                        text: bridge.queuePausedReason
                        color: Theme.inkSoft
                        font.family: Theme.family
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }
                }
                AppButton {
                    text: bridge.tr("완료 항목 비우기", bridge.uiLanguage)
                    kind: "quiet"
                    enabled: !bridge.busy
                    onClicked: bridge.clearCompletedQueueItems()
                }
                AppButton {
                    visible: bridge.queueActive
                    text: bridge.tr("현재 작업 후 일시정지", bridge.uiLanguage)
                    enabled: true
                    onClicked: bridge.pauseQueue()
                }
                AppButton {
                    visible: bridge.busy && bridge.queuePendingCount > 0
                    text: bridge.tr("현재 작업 중지", bridge.uiLanguage)
                    kind: "quiet"
                    onClicked: bridge.stopCurrentQueueJob()
                }
                AppButton {
                    visible: !bridge.queueActive
                    text: bridge.tr("큐 시작", bridge.uiLanguage)
                    kind: "primary"
                    enabled: bridge.queueCanStart
                    onClicked: bridge.startQueue()
                }
            }
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth

            Column {
                width: parent.width
                topPadding: 5

                Repeater {
                    model: bridge.queueItems
                    delegate: Item {
                        required property var modelData
                        width: parent.width
                        height: modelData.error ? 102 : 84

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            height: 1
                            color: Theme.line
                        }

                        RowLayout {
                            anchors.fill: parent
                            spacing: 16

                            Text {
                                Layout.preferredWidth: 28
                                text: modelData.position
                                color: Theme.inkFaint
                                font.family: Theme.family
                                font.pixelSize: 12
                                horizontalAlignment: Text.AlignHCenter
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 310
                                spacing: 3
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.code
                                    color: Theme.ink
                                    font.family: Theme.family
                                    font.pixelSize: 15
                                    font.weight: Font.DemiBold
                                    elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.direction_label + " · " + modelData.file_name
                                    color: Theme.inkFaint
                                    font.family: Theme.family
                                    font.pixelSize: 11
                                    elide: Text.ElideMiddle
                                }
                                Text {
                                    Layout.fillWidth: true
                                    visible: Boolean(modelData.error)
                                    text: modelData.error
                                    color: Theme.danger
                                    font.family: Theme.family
                                    font.pixelSize: 11
                                    wrapMode: Text.WordWrap
                                    maximumLineCount: 2
                                    elide: Text.ElideRight
                                }
                            }
                            ColumnLayout {
                                Layout.preferredWidth: 250
                                spacing: 4
                                Text {
                                    text: modelData.status_label
                                    color: modelData.status === "blocked" ? Theme.danger : Theme.inkSoft
                                    font.family: Theme.family
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.profile
                                    color: Theme.inkFaint
                                    font.family: Theme.family
                                    font.pixelSize: 11
                                    elide: Text.ElideRight
                                }
                            }
                            AppButton {
                                text: bridge.tr("위", bridge.uiLanguage)
                                kind: "quiet"
                                enabled: modelData.can_move_up
                                onClicked: bridge.moveQueueItem(modelData.item_id, -1)
                            }
                            AppButton {
                                text: bridge.tr("아래", bridge.uiLanguage)
                                kind: "quiet"
                                enabled: modelData.can_move_down
                                onClicked: bridge.moveQueueItem(modelData.item_id, 1)
                            }
                            AppButton {
                                text: bridge.tr("제거", bridge.uiLanguage)
                                kind: "quiet"
                                enabled: modelData.can_remove && !bridge.busy
                                onClicked: bridge.removeQueueItem(modelData.item_id)
                            }
                        }
                    }
                }

                Text {
                    visible: bridge.queueItems.length === 0
                    width: parent.width
                    topPadding: 42
                    text: bridge.tr("대기 중인 작업이 없습니다. 새 작업에서 큐에 추가하십시오.", bridge.uiLanguage)
                    color: Theme.inkFaint
                    font.family: Theme.family
                    font.pixelSize: 14
                    horizontalAlignment: Text.AlignHCenter
                }
            }
        }

        FooterBar {
            Layout.fillWidth: true
            title: bridge.tr("작품별 번역 세션과 체크포인트를 분리합니다.", bridge.uiLanguage)
            detail: bridge.tr("오류, 사용량 한도, 로그인 문제 또는 수동 검토가 남으면 다음 작업을 자동으로 시작하지 않습니다.", bridge.uiLanguage)
        }
    }
}
