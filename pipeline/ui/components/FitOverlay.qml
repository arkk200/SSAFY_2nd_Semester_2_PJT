// FitOverlay.qml — 부위별 핏 정보 반투명 오버레이
// DATA-022: 핏 판정 결과를 색상 코딩으로 실시간 표시
//
// 색상 매핑:
//   tight    → #FF4444 (빨강)
//   slim     → #FF8800 (주황)
//   regular  → #44CC44 (초록)
//   relaxed  → #4488FF (파랑)
//   oversized → #8844FF (보라)

import QtQuick 2.15
import QtQuick.Layouts 1.15

// 핏 오버레이 컴포넌트
Item {
    id: fitOverlay

    // Python 브릿지에서 전달받는 속성
    property bool fitVisible: false
    property string overallLabel: ""
    property string overallColor: "#888888"
    property string recommendation: ""
    property int confidencePercent: 0
    property var regions: []  // [{regionLabel, fitClassLabel, color, score}]

    visible: fitVisible
    anchors.fill: parent

    // 오버레이 패널 (우측 상단)
    Rectangle {
        id: overlayPanel
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 24
        width: 220
        height: contentColumn.implicitHeight + 32
        radius: 16
        color: "#CC1A1A2E"  // 반투명 다크 배경
        border.color: "#33FFFFFF"
        border.width: 1

        ColumnLayout {
            id: contentColumn
            anchors.fill: parent
            anchors.margins: 16
            spacing: 8

            // 제목
            Text {
                text: "핏 분석"
                color: "#FFFFFF"
                font.pixelSize: 16
                font.bold: true
                Layout.alignment: Qt.AlignHCenter
            }

            // 종합 핏 클래스
            Rectangle {
                Layout.fillWidth: true
                height: 36
                radius: 8
                color: fitOverlay.overallColor
                opacity: 0.9

                Text {
                    anchors.centerIn: parent
                    text: fitOverlay.overallLabel
                    color: "#FFFFFF"
                    font.pixelSize: 14
                    font.bold: true
                }
            }

            // 구분선
            Rectangle {
                Layout.fillWidth: true
                height: 1
                color: "#33FFFFFF"
            }

            // 부위별 핏 정보
            Repeater {
                model: fitOverlay.regions

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    // 색상 인디케이터
                    Rectangle {
                        width: 12
                        height: 12
                        radius: 6
                        color: modelData.color || "#888888"
                    }

                    // 부위 이름
                    Text {
                        text: modelData.regionLabel || ""
                        color: "#CCCCCC"
                        font.pixelSize: 13
                        Layout.preferredWidth: 40
                    }

                    // 핏 클래스 라벨
                    Text {
                        text: modelData.fitClassLabel || ""
                        color: modelData.color || "#888888"
                        font.pixelSize: 13
                        font.bold: true
                        Layout.fillWidth: true
                    }

                    // 점수 바
                    Rectangle {
                        width: 40
                        height: 6
                        radius: 3
                        color: "#33FFFFFF"

                        Rectangle {
                            width: parent.width * (modelData.score || 0)
                            height: parent.height
                            radius: 3
                            color: modelData.color || "#888888"
                        }
                    }
                }
            }

            // 구분선
            Rectangle {
                Layout.fillWidth: true
                height: 1
                color: "#33FFFFFF"
            }

            // 추천 사이즈 + 신뢰도
            RowLayout {
                Layout.fillWidth: true

                Text {
                    text: "추천: " + fitOverlay.recommendation
                    color: "#FFFFFF"
                    font.pixelSize: 14
                    font.bold: true
                }

                Item { Layout.fillWidth: true }

                Text {
                    text: fitOverlay.confidencePercent + "%"
                    color: "#AAAAAA"
                    font.pixelSize: 12
                }
            }
        }
    }
}
