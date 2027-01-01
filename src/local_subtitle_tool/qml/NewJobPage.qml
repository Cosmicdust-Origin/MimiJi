// qmllint disable unqualified
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."
import "components"

Item {
    id: root
    // Near the minimum window size the settings column gives way to the video column.
    readonly property bool narrow: width < 860

    // Videos can be dropped anywhere on the page.
    DropArea {
        id: dropArea
        objectName: "videoDropArea"
        anchors.fill: parent
        enabled: !bridge.resumeSettingsMode
        onDropped: drop => {
            const videos = []
            for (let index = 0; index < drop.urls.length; index++)
                videos.push(drop.urls[index].toString())
            if (videos.length > 0) {
                drop.accept(Qt.CopyAction)
                bridge.enqueueDroppedVideos(videos)
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        PageHeader {
            Layout.fillWidth: true
            eyebrow: "New job"
            title: bridge.resumeSettingsMode ? bridge.tr("번역 설정을 바꿔서 이어하기", bridge.uiLanguage) : bridge.tr("자막 작업", bridge.uiLanguage)
            description: bridge.resumeSettingsMode
                         ? bridge.tr("완료된 배치는 유지하고 남은 배치에만 새 설정을 적용합니다.", bridge.uiLanguage)
                         : bridge.tr("영상과 번역 설정을 확인한 뒤 작업을 시작합니다.", bridge.uiLanguage)
            // The transcription device summary is shown once, in the window's top bar.
            Text {
                visible: bridge.diarizationEnabled
                text: bridge.diarizationReady ? bridge.tr("화자 분리 사용", bridge.uiLanguage) : bridge.tr("화자 분리 준비 필요", bridge.uiLanguage)
                color: bridge.diarizationReady ? Theme.inkFaint : Theme.danger
                font.family: Theme.family
                font.pixelSize: 12
            }
            AppButton {
                visible: bridge.resumeSettingsMode
                text: bridge.tr("변경 취소", bridge.uiLanguage)
                kind: "quiet"
                onClicked: bridge.cancelResumeSettings()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 620
                Layout.rightMargin: root.narrow ? 18 : 28
                Layout.topMargin: 22
                spacing: 0

                Text {
                    text: bridge.tr("입력 영상", bridge.uiLanguage)
                    color: Theme.ink
                    font.family: Theme.family
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                Text {
                    text: "MP4, MKV, MOV, AVI"
                    color: Theme.inkFaint
                    font.family: Theme.family
                    font.pixelSize: 12
                    Layout.topMargin: 4
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    Layout.topMargin: 16
                    color: Theme.line
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 60
                    spacing: 16
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Text {
                            Layout.fillWidth: true
                            text: bridge.fileName
                            color: Theme.ink
                            font.family: Theme.family
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                            elide: Text.ElideMiddle
                        }
                        Text {
                            text: bridge.fileMeta
                            color: Theme.inkFaint
                            font.family: Theme.family
                            font.pixelSize: 12
                        }
                    }
                    AppButton {
                        text: bridge.videoPath ? bridge.tr("다른 파일", bridge.uiLanguage) : bridge.tr("파일 선택", bridge.uiLanguage)
                        kind: "quiet"
                        enabled: !bridge.resumeSettingsMode
                        onClicked: bridge.chooseVideo()
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: Theme.line
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(122, dropText.implicitHeight + 28)
                    Layout.topMargin: 18
                    color: "transparent"
                    border.width: 1
                    border.color: dropArea.containsDrag ? Theme.accent : Theme.lineDark

                    BracketFrame { size: 14 }

                    Column {
                        id: dropText
                        anchors.centerIn: parent
                        width: parent.width - 28
                        spacing: 6
                        Text {
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            text: bridge.tr("영상을 끌어 놓으면 작업 큐에 준비합니다.", bridge.uiLanguage)
                            color: Theme.ink
                            font.family: Theme.family
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        Text {
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            text: bridge.tr("여러 개도 놓은 순서대로 추가하며, 이 화면에서 바로 시작할 수 있습니다.", bridge.uiLanguage)
                            color: Theme.inkFaint
                            font.family: Theme.family
                            font.pixelSize: 12
                        }
                        Text {
                            width: parent.width
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            text: bridge.tr("여기를 눌러 여러 파일을 선택해도 큐에 추가됩니다.", bridge.uiLanguage)
                            color: Theme.inkFaint
                            font.family: Theme.family
                            font.pixelSize: 12
                        }
                    }
                    MouseArea {
                        anchors.fill: parent
                        enabled: !bridge.resumeSettingsMode
                        cursorShape: Qt.PointingHandCursor
                        onClicked: bridge.chooseVideo()
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.topMargin: 12
                    Layout.preferredHeight: queuedPreview.implicitHeight + 24
                    visible: bridge.queueWaitingItems.length > 0 && !bridge.queueActive
                    color: Theme.paperDeep
                    border.width: 1
                    border.color: Theme.line
                    radius: 5

                    ColumnLayout {
                        id: queuedPreview
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 12
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                Layout.fillWidth: true
                                text: bridge.tr("시작할 작업", bridge.uiLanguage)
                                color: Theme.ink
                                font.family: Theme.family
                                font.pixelSize: 13
                                font.weight: Font.DemiBold
                            }
                            Text {
                                text: bridge.queueWaitingItems.length + bridge.tr("개 대기 중", bridge.uiLanguage)
                                color: Theme.inkSoft
                                font.family: Theme.family
                                font.pixelSize: 12
                            }
                        }

                        Repeater {
                            model: bridge.queueWaitingItems.slice(0, 3)
                            delegate: Text {
                                required property var modelData
                                Layout.fillWidth: true
                                text: "· " + modelData.code
                                color: Theme.inkFaint
                                font.family: Theme.family
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                        }
                        Text {
                            visible: bridge.queueWaitingItems.length > 3
                            text: bridge.tr("그 밖에 ", bridge.uiLanguage)
                                  + (bridge.queueWaitingItems.length - 3)
                                  + bridge.tr("개", bridge.uiLanguage)
                            color: Theme.inkFaint
                            font.family: Theme.family
                            font.pixelSize: 11
                        }
                    }
                }
                Item { Layout.fillHeight: true }
            }

            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: 1
                color: Theme.line
            }

            // The settings column scrolls when it is taller than the window.
            ScrollView {
                id: settingsScroll
                Layout.preferredWidth: root.narrow ? 350 : 440
                Layout.fillHeight: true
                Layout.leftMargin: root.narrow ? 18 : 28
                clip: true
                contentWidth: availableWidth
                contentHeight: settingsColumn.implicitHeight + 40

            ColumnLayout {
                id: settingsColumn
                y: 22
                width: settingsScroll.availableWidth - 14
                spacing: 0

                Text {
                    text: bridge.tr("번역", bridge.uiLanguage)
                    color: Theme.ink
                    font.family: Theme.family
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                Text {
                    text: bridge.tr("구독 로그인 · API 과금 사용 안 함", bridge.uiLanguage)
                    color: Theme.inkFaint
                    font.family: Theme.family
                    font.pixelSize: 12
                    Layout.topMargin: 4
                }
                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: 8
                    spacing: 10
                    Text {
                        Layout.fillWidth: true
                        text: bridge.accountsBusy ? bridge.tr("계정 상태를 확인하고 있습니다.", bridge.uiLanguage) : bridge.providerAccountText
                        color: bridge.providerAccountReady || bridge.accountsBusy ? Theme.inkSoft : Theme.danger
                        font.family: Theme.family
                        font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                    Text {
                        text: bridge.tr("계정 관리", bridge.uiLanguage)
                        color: Theme.ink
                        font.family: Theme.family
                        font.pixelSize: 12
                        font.underline: accountLink.containsMouse
                        MouseArea {
                            id: accountLink
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            enabled: !bridge.busy
                            onClicked: bridge.showScreen("settings")
                        }
                    }
                }

                GridLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: 14
                    columns: 2
                    columnSpacing: 16
                    rowSpacing: 0

                    Text { text: bridge.tr("원본 → 자막", bridge.uiLanguage); color: Theme.inkSoft; font.family: Theme.family; font.pixelSize: 12 }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        ChoiceBox {
                            objectName: "sourceLanguageBox"
                            Layout.fillWidth: true
                            Layout.preferredWidth: 100
                            model: bridge.languageNames
                            currentIndex: Math.max(0, bridge.languageCodes.indexOf(bridge.formSourceLanguage))
                            enabled: !bridge.resumeSettingsMode
                            onActivated: index => bridge.formSourceLanguage = bridge.languageCodes[index]
                        }
                        Text { text: "→"; color: Theme.inkFaint; font.family: Theme.family; font.pixelSize: 14 }
                        ChoiceBox {
                            objectName: "targetLanguageBox"
                            Layout.fillWidth: true
                            Layout.preferredWidth: 100
                            model: bridge.languageNames
                            currentIndex: Math.max(0, bridge.languageCodes.indexOf(bridge.formTargetLanguage))
                            enabled: !bridge.resumeSettingsMode
                            onActivated: index => bridge.formTargetLanguage = bridge.languageCodes[index]
                        }
                    }
                    Text { text: bridge.tr("제공자", bridge.uiLanguage); color: Theme.inkSoft; font.family: Theme.family; font.pixelSize: 12 }
                    ChoiceBox {
                        Layout.fillWidth: true
                        model: ["codex", "claude"]
                        textRole: ""
                        currentIndex: model.indexOf(bridge.provider)
                        displayText: bridge.providerLabel
                        onActivated: bridge.provider = currentText
                    }
                    Text { text: bridge.tr("모델", bridge.uiLanguage); color: Theme.inkSoft; font.family: Theme.family; font.pixelSize: 12 }
                    ChoiceBox {
                        Layout.fillWidth: true
                        model: bridge.modelLabels
                        currentIndex: Math.max(0, bridge.modelOptions.indexOf(bridge.model))
                        onActivated: index => bridge.model = bridge.modelOptions[index]
                    }
                    Text { text: bridge.tr("사고 수준", bridge.uiLanguage); color: Theme.inkSoft; font.family: Theme.family; font.pixelSize: 12 }
                    ChoiceBox {
                        Layout.fillWidth: true
                        model: bridge.reasoningLabels
                        currentIndex: Math.max(0, bridge.reasoningOptions.indexOf(bridge.reasoning))
                        onActivated: index => bridge.reasoning = bridge.reasoningOptions[index]
                    }
                    Text { text: bridge.tr("처리 속도", bridge.uiLanguage); color: Theme.inkSoft; font.family: Theme.family; font.pixelSize: 12 }
                    ChoiceBox {
                        Layout.fillWidth: true
                        model: bridge.speedLabels
                        currentIndex: Math.max(0, bridge.speedOptions.indexOf(bridge.speedMode))
                        enabled: bridge.provider === "codex"
                        onActivated: index => bridge.speedMode = bridge.speedOptions[index]
                    }
                    Text { text: bridge.tr("작품 제목", bridge.uiLanguage); color: Theme.inkSoft; font.family: Theme.family; font.pixelSize: 12 }
                    LineField {
                        Layout.fillWidth: true
                        text: bridge.code
                        placeholderText: bridge.tr("영상을 고르면 파일 이름에서 채웁니다", bridge.uiLanguage)
                        enabled: !bridge.resumeSettingsMode
                        onTextEdited: bridge.code = text
                    }
                }
                Text {
                    Layout.fillWidth: true
                    Layout.topMargin: 4
                    text: bridge.tr("파일 이름에서 자동으로 채운 제목입니다. 결과 파일 이름에 쓰이니 필요하면 고치십시오.", bridge.uiLanguage)
                    color: Theme.inkFaint
                    font.family: Theme.family
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
                Text {
                    text: bridge.tr("용어·고유명사 힌트 (선택)", bridge.uiLanguage)
                    color: Theme.inkSoft
                    font.family: Theme.family
                    font.pixelSize: 12
                    Layout.topMargin: 14
                }
                LineField {
                    Layout.fillWidth: true
                    Layout.topMargin: 4
                    text: bridge.termHints
                    placeholderText: bridge.tr("예: 역모, 도승지, 중전 (쉼표로 구분)", bridge.uiLanguage)
                    enabled: !bridge.resumeSettingsMode
                    onTextEdited: bridge.termHints = text
                }
                Text {
                    Layout.fillWidth: true
                    Layout.topMargin: 4
                    text: bridge.tr("자주 나오는 이름이나 용어를 적으면 전사와 번역이 그 표기로 맞춰집니다.", bridge.uiLanguage)
                    color: Theme.inkFaint
                    font.family: Theme.family
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }

                Text {
                    text: bridge.tr("출력 위치", bridge.uiLanguage)
                    color: Theme.ink
                    font.family: Theme.family
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                    Layout.topMargin: 24
                }
                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: 8
                    LineField {
                        Layout.fillWidth: true
                        text: bridge.outputDir
                        placeholderText: bridge.tr("출력 폴더를 선택하십시오.", bridge.uiLanguage)
                        enabled: !bridge.resumeSettingsMode
                        onTextEdited: bridge.outputDir = text
                    }
                    AppButton {
                        text: bridge.tr("선택", bridge.uiLanguage)
                        kind: "quiet"
                        enabled: !bridge.resumeSettingsMode
                        onClicked: bridge.chooseOutput()
                    }
                }
                Text {
                    Layout.fillWidth: true
                    Layout.topMargin: 4
                    text: bridge.tr("따로 고르지 않으면 영상이 있는 폴더 안에 작품 제목 이름의 폴더를 만들어 저장합니다.", bridge.uiLanguage)
                    color: Theme.inkFaint
                    font.family: Theme.family
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }
            }
        }

        FooterBar {
            Layout.fillWidth: true
            title: bridge.resumeSettingsMode
                   ? bridge.tr("남은 번역 배치에 적용할 설정을 확인하십시오.", bridge.uiLanguage)
                   : bridge.diarizationEnabled && !bridge.diarizationReady
                   ? bridge.tr("고급 설정에서 화자 분리를 준비하십시오.", bridge.uiLanguage)
                   : bridge.busy
                     ? (bridge.canEnqueue
                        ? bridge.tr("작업 중입니다. 이 영상을 큐에 추가할 수 있습니다.", bridge.uiLanguage)
                        : bridge.tr("작업 중입니다. 다음 영상을 골라 큐에 추가하십시오.", bridge.uiLanguage))
                   : bridge.canStart
                     ? bridge.tr("작업을 시작할 수 있습니다.", bridge.uiLanguage)
                     : bridge.queueCanStart
                       ? bridge.queuePendingCount + bridge.tr("개 작업을 시작할 수 있습니다.", bridge.uiLanguage)
                     : bridge.tr("영상과 출력 폴더를 선택하십시오.", bridge.uiLanguage)
            detail: bridge.resumeSettingsMode
                    ? bridge.tr("완료된 배치와 보류 배치는 자동으로 다시 요청하지 않습니다.", bridge.uiLanguage)
                    : bridge.tr("완료 파일 6개를 출력합니다. 전사와 번역 체크포인트는 자동 저장됩니다.", bridge.uiLanguage)
                      + " · " + bridge.tr("큐", bridge.uiLanguage) + " "
                      + bridge.queuePendingCount + "/" + bridge.queueCapacity
            AppButton {
                objectName: "enqueueButton"
                visible: !bridge.resumeSettingsMode && (bridge.busy || bridge.canStart)
                text: bridge.tr("큐에 추가", bridge.uiLanguage)
                kind: bridge.busy ? "primary" : "default"
                enabled: bridge.canEnqueue
                onClicked: bridge.enqueueJob()
            }
            AppButton {
                visible: !bridge.resumeSettingsMode && bridge.queueCount > 0
                text: bridge.tr("작업 큐 보기", bridge.uiLanguage)
                kind: "quiet"
                onClicked: bridge.showScreen("queue")
            }
            AppButton {
                visible: !bridge.busy || bridge.resumeSettingsMode
                text: bridge.resumeSettingsMode
                      ? bridge.tr("새 설정으로 이어하기", bridge.uiLanguage)
                      : bridge.canStart
                        ? bridge.tr("이 영상 자막 생성", bridge.uiLanguage)
                        : bridge.queueCanStart
                          ? bridge.queuePendingCount + bridge.tr("개 작업 시작", bridge.uiLanguage)
                          : bridge.tr("자막 생성", bridge.uiLanguage)
                kind: "primary"
                enabled: bridge.resumeSettingsMode
                         ? bridge.canStart
                         : bridge.canStart || bridge.queueCanStart
                onClicked: {
                    if (bridge.resumeSettingsMode)
                        bridge.startResumeWithChangedSettings()
                    else if (bridge.canStart)
                        bridge.startJob()
                    else
                        bridge.startQueue()
                }
            }
        }
    }
}
