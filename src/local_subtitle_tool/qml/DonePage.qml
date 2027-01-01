// qmllint disable unqualified
import QtQuick
import QtQuick.Layouts
import "."
import "components"

Item {
    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        PageHeader {
            Layout.fillWidth: true
            eyebrow: bridge.resultCode
            title: bridge.completedQueueResults.length > 1
                   ? bridge.completedQueueResults.length + bridge.tr("개 작업이 끝났습니다", bridge.uiLanguage)
                   : bridge.tr("작업이 끝났습니다", bridge.uiLanguage)
            description: bridge.tr("결과 파일을 저장하고 자동 검사를 마쳤습니다.", bridge.uiLanguage)
            AppButton { text: bridge.tr("새 작업", bridge.uiLanguage); onClicked: bridge.newJob() }
            AppButton {
                text: bridge.tr("자막 폴더 열기", bridge.uiLanguage)
                kind: "primary"
                onClicked: bridge.openResultFolder()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            ColumnLayout {
                Layout.preferredWidth: 430
                Layout.fillHeight: true
                Layout.rightMargin: 30
                Layout.topMargin: 22
                spacing: 0
                Text { text: bridge.tr("실제 작업 시간", bridge.uiLanguage); color: Theme.inkFaint; font.family: Theme.family; font.pixelSize: 12 }
                Text { text: bridge.resultElapsedText; color: Theme.ink; font.family: Theme.family; font.pixelSize: 29; font.weight: Font.Medium; Layout.topMargin: 7 }

                Text {
                    visible: bridge.completedQueueResults.length > 1
                    text: bridge.tr("이번 큐 결과", bridge.uiLanguage)
                    color: Theme.ink
                    font.family: Theme.family
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                    Layout.topMargin: 18
                }
                ListView {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(168, bridge.completedQueueResults.length * 42)
                    Layout.topMargin: 6
                    visible: bridge.completedQueueResults.length > 1
                    clip: true
                    model: bridge.completedQueueResults
                    delegate: Item {
                        required property var modelData
                        width: ListView.view.width
                        height: 42
                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            height: 1
                            color: Theme.line
                        }
                        RowLayout {
                            anchors.fill: parent
                            spacing: 8
                            Text {
                                Layout.fillWidth: true
                                text: modelData.code
                                color: Theme.inkSoft
                                font.family: Theme.family
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }
                            AppButton {
                                text: bridge.tr("폴더 열기", bridge.uiLanguage)
                                kind: "quiet"
                                onClicked: bridge.openPath(modelData.output_dir)
                            }
                        }
                    }
                }

                Column {
                    Layout.fillWidth: true
                    Layout.topMargin: 20
                    Repeater {
                        model: bridge.resultMetrics
                        delegate: Item {
                            required property var modelData
                            width: parent.width
                            height: 38
                            Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: 1; color: Theme.line }
                            Text { anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter; text: modelData.label; color: Theme.inkSoft; font.family: Theme.family; font.pixelSize: 12 }
                            Text { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: modelData.value; color: Theme.ink; font.family: Theme.family; font.pixelSize: 13; font.weight: Font.DemiBold }
                        }
                    }
                }
                Item { Layout.fillHeight: true }
            }

            Rectangle { Layout.fillHeight: true; Layout.preferredWidth: 1; color: Theme.line }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: 28
                Layout.topMargin: 22
                spacing: 0
                Text { text: bridge.tr("결과 파일", bridge.uiLanguage); color: Theme.ink; font.family: Theme.family; font.pixelSize: 15; font.weight: Font.DemiBold }
                Text { text: bridge.tr("파일 이름을 누르면 기본 프로그램으로 엽니다.", bridge.uiLanguage); color: Theme.inkFaint; font.family: Theme.family; font.pixelSize: 12; Layout.topMargin: 4 }

                Column {
                    Layout.fillWidth: true
                    Layout.topMargin: 13
                    Repeater {
                        model: bridge.resultFiles
                        delegate: Item {
                            required property var modelData
                            width: parent.width
                            height: 42
                            Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: 1; color: Theme.line }
                            Text { anchors.left: parent.left; anchors.right: sizeText.left; anchors.rightMargin: 15; anchors.verticalCenter: parent.verticalCenter; text: modelData.name; color: Theme.ink; font.family: Theme.family; font.pixelSize: 12; font.weight: Font.DemiBold; elide: Text.ElideMiddle }
                            Text { id: sizeText; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: modelData.size; color: Theme.inkFaint; font.family: Theme.family; font.pixelSize: 11 }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: bridge.openPath(modelData.path) }
                        }
                    }
                }
                Item { Layout.fillHeight: true }
            }
        }

        FooterBar {
            Layout.fillWidth: true
            title: bridge.tr("SRT 구조와 번역 품질 검사를 완료했습니다.", bridge.uiLanguage)
            detail: bridge.tr("결과 보고서에서 CUDA 사용 여부와 검증 수치를 확인할 수 있습니다.", bridge.uiLanguage)
            AppButton { text: bridge.tr("출력 폴더 열기", bridge.uiLanguage); kind: "primary"; onClicked: bridge.openResultFolder() }
        }
    }
}
