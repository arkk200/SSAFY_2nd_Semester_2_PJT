// GarmentInfo.qml — 의류 정보 카드
// DATA-023: SKU, 브랜드, 카테고리, 신뢰도 표시

import QtQuick 2.15
import QtQuick.Layouts 1.15

Item {
    id: garmentInfo

    // Python 브릿지에서 전달받는 속성
    property bool infoVisible: false
    property string sku: ""
    property string brand: ""
    property string category: ""
    property int confidencePercent: 0

    visible: infoVisible
    height: 64

    Rectangle {
        anchors.fill: parent
        color: "#CC1A1A2E"
        radius: 12
        border.color: "#33FFFFFF"
        border.width: 1

        RowLayout {
            anchors.fill: parent
            anchors.margins: 12
            spacing: 16

            // 의류 정보
            ColumnLayout {
                spacing: 2

                Text {
                    text: garmentInfo.sku
                    color: "#FFFFFF"
                    font.pixelSize: 14
                    font.bold: true
                }

                Text {
                    text: garmentInfo.brand + (garmentInfo.category ? " / " + garmentInfo.category : "")
                    color: "#AAAAAA"
                    font.pixelSize: 12
                }
            }

            Item { Layout.fillWidth: true }

            // 신뢰도
            ColumnLayout {
                spacing: 2
                Layout.alignment: Qt.AlignRight

                Text {
                    text: "신뢰도"
                    color: "#888888"
                    font.pixelSize: 10
                    Layout.alignment: Qt.AlignHCenter
                }

                Text {
                    text: garmentInfo.confidencePercent + "%"
                    color: garmentInfo.confidencePercent >= 80 ? "#44CC44" : "#FF8800"
                    font.pixelSize: 16
                    font.bold: true
                    Layout.alignment: Qt.AlignHCenter
                }
            }
        }
    }
}
