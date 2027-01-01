// qmllint disable unqualified
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."
import "components"

Item {
    id: root
    objectName: "queuePage"
    property string dragItemId: ""
    property int dragTargetIndex: -1
    // The row moved with the keyboard keeps the focus after the list is rebuilt.
    property string focusItemId: ""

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
                enabled: bridge.queueCanAdd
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
                    Layout.horizontalStretchFactor: 1
                    spacing: 3
                    Text {
                        Layout.fillWidth: true
                        elide: Text.ElideRight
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
                    visible: bridge.busy && bridge.queueRunning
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

        Flickable {
            id: queueScroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: width
            contentHeight: queueColumn.height
            boundsBehavior: Flickable.StopAtBounds
            interactive: root.dragItemId.length === 0
            ScrollBar.vertical: ScrollBar { }

            Column {
                id: queueColumn
                width: parent.width
                topPadding: 5

                Text {
                    visible: bridge.queueCurrentItems.length > 0
                    width: parent.width
                    topPadding: 16
                    bottomPadding: 8
                    text: bridge.tr("현재 작업과 확인이 필요한 작업", bridge.uiLanguage)
                    color: Theme.inkFaint
                    font.family: Theme.family
                    font.pixelSize: 11
                    font.letterSpacing: 0.8
                }

                Repeater {
                    model: bridge.queueCurrentItems
                    delegate: Item {
                        required property var modelData
                        width: parent.width
                        height: Math.max(84, currentRow.implicitHeight + 24)

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            height: 1
                            color: Theme.line
                        }

                        RowLayout {
                            id: currentRow
                            anchors.fill: parent
                            spacing: 16

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 310
                                spacing: 3
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.code
                                    color: Theme.ink
                                    font.family: Theme.mono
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
                                Layout.fillWidth: true
                                Layout.preferredWidth: 150
                                Layout.maximumWidth: 250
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
                                visible: modelData.status === "review"
                                text: modelData.status === "review"
                                      ? bridge.tr("검토 열기", bridge.uiLanguage)
                                      : bridge.tr("현재 항목", bridge.uiLanguage)
                                kind: "quiet"
                                enabled: modelData.status === "review" && !bridge.busy
                                onClicked: bridge.showScreen("review")
                            }
                            AppButton {
                                objectName: "queueSkip"
                                // Only the item that stopped the queue can be passed over.
                                visible: modelData.status === "blocked" && modelData.current
                                         && bridge.queueWaitingItems.length > 0
                                text: bridge.tr("건너뛰기", bridge.uiLanguage)
                                enabled: !bridge.busy && !bridge.reviewBusy
                                onClicked: bridge.skipQueueItem(modelData.item_id)
                            }
                            AppButton {
                                objectName: "queueRetry"
                                visible: modelData.status === "blocked"
                                text: bridge.tr("다시 시도", bridge.uiLanguage)
                                enabled: !bridge.reviewBusy
                                onClicked: bridge.retryQueueItem(modelData.item_id)
                            }
                            AppButton {
                                objectName: "queueRemoveBlocked"
                                visible: modelData.status === "blocked"
                                text: bridge.tr("제거", bridge.uiLanguage)
                                kind: "quiet"
                                onClicked: bridge.removeQueueItem(modelData.item_id)
                            }
                        }
                    }
                }

                Text {
                    visible: bridge.queueWaitingItems.length > 0
                    width: parent.width
                    topPadding: 22
                    bottomPadding: 8
                    text: bridge.tr("대기 ", bridge.uiLanguage)
                          + bridge.queueWaitingItems.length
                          + bridge.tr("개 · 손잡이를 끌거나 선택해 ↑↓ 키로 순서를 바꿀 수 있습니다", bridge.uiLanguage)
                    color: Theme.inkFaint
                    font.family: Theme.family
                    font.pixelSize: 11
                    font.letterSpacing: 0.4
                }

                Repeater {
                    model: bridge.queueWaitingItems
                    delegate: Item {
                        id: waitingRow
                        required property var modelData
                        required property int index
                        width: parent.width
                        height: 78
                        z: reorderDrag.active ? 10 : 0
                        transform: Translate {
                            y: reorderDrag.active ? reorderDrag.activeTranslation.y : 0
                        }

                        Rectangle {
                            anchors.fill: parent
                            color: reorderDrag.active ? Theme.hover : Theme.paper
                            border.width: reorderDrag.active ? 1 : 0
                            border.color: Theme.lineDark
                            radius: 5
                        }
                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            height: 2
                            visible: root.dragItemId.length > 0
                                     && root.dragTargetIndex === index
                            color: Theme.accent
                        }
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

                            Rectangle {
                                objectName: "queueDragHandle"
                                Layout.preferredWidth: 34
                                Layout.preferredHeight: 34
                                color: dragHover.hovered ? Theme.hover : Theme.paperDeep
                                border.width: activeFocus ? 2 : 1
                                border.color: activeFocus ? Theme.accent : Theme.line
                                radius: 5
                                activeFocusOnTab: true
                                Accessible.role: Accessible.Button
                                Accessible.name: bridge.tr("순서 이동", bridge.uiLanguage)
                                // Up and Down move the row one place, as an alternative to dragging.
                                Keys.onPressed: event => {
                                    if (event.key !== Qt.Key_Up && event.key !== Qt.Key_Down)
                                        return
                                    event.accepted = true
                                    const target = index + (event.key === Qt.Key_Up ? -1 : 1)
                                    if (target < 0 || target >= bridge.queueWaitingItems.length)
                                        return
                                    root.focusItemId = waitingRow.modelData.item_id
                                    bridge.moveQueueItemTo(waitingRow.modelData.item_id, target)
                                }
                                Component.onCompleted: {
                                    if (root.focusItemId === waitingRow.modelData.item_id)
                                        forceActiveFocus()
                                }
                                Text {
                                    anchors.centerIn: parent
                                    text: "≡"
                                    color: Theme.inkSoft
                                    font.family: Theme.family
                                    font.pixelSize: 18
                                }
                                HoverHandler { id: dragHover }
                                DragHandler {
                                    id: reorderDrag
                                    target: null
                                    xAxis.enabled: false
                                    grabPermissions: PointerHandler.CanTakeOverFromAnything
                                    onActiveChanged: {
                                        if (active) {
                                            root.dragItemId = waitingRow.modelData.item_id
                                            root.dragTargetIndex = index
                                        } else if (root.dragItemId === waitingRow.modelData.item_id) {
                                            const targetIndex = root.dragTargetIndex
                                            root.dragItemId = ""
                                            root.dragTargetIndex = -1
                                            bridge.moveQueueItemTo(waitingRow.modelData.item_id, targetIndex)
                                        }
                                    }
                                    onActiveTranslationChanged: {
                                        if (!active)
                                            return
                                        const offset = Math.round(activeTranslation.y / waitingRow.height)
                                        root.dragTargetIndex = Math.max(
                                            0,
                                            Math.min(bridge.queueWaitingItems.length - 1, index + offset)
                                        )
                                    }
                                }
                            }
                            Text {
                                Layout.preferredWidth: 28
                                text: index + 1
                                color: Theme.inkFaint
                                font.family: Theme.family
                                font.pixelSize: 12
                                horizontalAlignment: Text.AlignHCenter
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 3
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.code
                                    color: Theme.ink
                                    font.family: Theme.mono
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
                            }
                            Text {
                                Layout.preferredWidth: 210
                                text: modelData.profile
                                color: Theme.inkFaint
                                font.family: Theme.family
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                            AppButton {
                                text: bridge.tr("제거", bridge.uiLanguage)
                                kind: "quiet"
                                enabled: modelData.can_remove
                                onClicked: bridge.removeQueueItem(modelData.item_id)
                            }
                        }
                    }
                }

                Text {
                    visible: bridge.queueCompletedItems.length > 0
                    width: parent.width
                    topPadding: 22
                    bottomPadding: 8
                    text: bridge.tr("완료 ", bridge.uiLanguage)
                          + bridge.queueCompletedItems.length
                          + bridge.tr("개", bridge.uiLanguage)
                    color: Theme.inkFaint
                    font.family: Theme.family
                    font.pixelSize: 11
                    font.letterSpacing: 0.4
                }

                Repeater {
                    model: bridge.queueCompletedItems
                    delegate: Item {
                        required property var modelData
                        width: parent.width
                        height: 66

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
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 3
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.code
                                    color: Theme.inkSoft
                                    font.family: Theme.family
                                    font.pixelSize: 14
                                    font.weight: Font.DemiBold
                                    elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.file_name
                                    color: Theme.inkFaint
                                    font.family: Theme.family
                                    font.pixelSize: 11
                                    elide: Text.ElideMiddle
                                }
                            }
                            AppButton {
                                text: bridge.tr("결과 폴더", bridge.uiLanguage)
                                kind: "quiet"
                                onClicked: bridge.openPath(modelData.output_dir)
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
            detail: bridge.tr("오류가 난 영상은 건너뛰고 계속합니다. 사용량 한도, 로그인 문제, 수동 검토가 남으면 멈춥니다.", bridge.uiLanguage)
        }
    }
}
