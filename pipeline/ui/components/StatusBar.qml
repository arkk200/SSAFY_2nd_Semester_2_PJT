// StatusBar.qml — 파이프라인 상태바
// DATA-023: FPS, QoS 레벨, 파이프라인 상태 표시

import QtQuick 2.15
import QtQuick.Layouts 1.15

Item {
    id: statusBar

    // Python 브릿지에서 전달받는 속성
    property string fpsDisplay: "0fps"
    property string qosLabel: "높음"
    property int qosLevel: 1
    property bool pipelineActive: false

    height: 32

    Rectangle {
        anchors.fill: parent
        color: "#AA1A1A2E"
        border.color: "#22FFFFFF"
        border.width: 1

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            spacing: 16

            // FPS 표시
            RowLayout {
                spacing: 4

                // FPS 인디케이터 (활성: 녹색, 비활성: 적색)
                Rectangle {
                    width: 8
                    height: 8
                    radius: 4
                    color: statusBar.pipelineActive ? "#44CC44" : "#FF4444"
                }

                Text {
                    text: "FPS: " + statusBar.fpsDisplay
                    color: "#CCCCCC"
                    font.pixelSize: 12
                    font.family: "monospace"
                }
            }

            Item { Layout.fillWidth: true }

            // QoS 레벨 표시
            Text {
                text: "QoS: " + statusBar.qosLabel
                color: {
                    if (statusBar.qosLevel <= 1) return "#44CC44"  // ULTRA, HIGH
                    if (statusBar.qosLevel === 2) return "#FF8800" // MEDIUM
                    return "#FF4444"                                // LOW, MINIMAL
                }
                font.pixelSize: 12
                font.family: "monospace"
            }
        }
    }
}
