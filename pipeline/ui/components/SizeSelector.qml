// SizeSelector.qml — 사이즈 선택 버튼 바
// DATA-023: S/M/L/XL 사이즈 선택, 터치 이벤트 → Python 콜백

import QtQuick 2.15
import QtQuick.Layouts 1.15

Item {
    id: sizeSelector

    // Python 브릿지에서 전달받는 속성
    property var sizes: ["S", "M", "L", "XL"]
    property string selectedSize: "M"

    // 사이즈 선택 시그널 (Python 콜백 연결용)
    signal sizeSelected(string size)

    height: 48

    Rectangle {
        anchors.fill: parent
        color: "#CC1A1A2E"
        radius: 12
        border.color: "#33FFFFFF"
        border.width: 1

        RowLayout {
            anchors.centerIn: parent
            spacing: 8

            Repeater {
                model: sizeSelector.sizes

                Rectangle {
                    width: 48
                    height: 36
                    radius: 8
                    color: modelData === sizeSelector.selectedSize
                        ? "#44CC44"
                        : "#33FFFFFF"

                    Text {
                        anchors.centerIn: parent
                        text: modelData
                        color: modelData === sizeSelector.selectedSize
                            ? "#FFFFFF"
                            : "#AAAAAA"
                        font.pixelSize: 14
                        font.bold: modelData === sizeSelector.selectedSize
                    }

                    MouseArea {
                        anchors.fill: parent
                        onClicked: {
                            sizeSelector.selectedSize = modelData
                            sizeSelector.sizeSelected(modelData)
                        }
                    }
                }
            }
        }
    }
}
