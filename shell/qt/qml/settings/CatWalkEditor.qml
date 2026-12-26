import QtQuick
import QtQuick.Layouts
import theme 1.0
import Jugoo.Center 1.0
import "../components"

// The wait between the cat's walks: from … to …. Each end is its own setting
// and pushes the other one, so the range is never upside down.
Rectangle {
    id: root
    property var definition: ({})
    property var values: ({})
    readonly property string lowKey: definition.key || ""
    readonly property string highKey: lowKey + "_max"
    readonly property int low: Number(values[lowKey] || 1)
    readonly property int high: Math.max(low, Number(values[highKey] || 1))

    function save(from, to) {
        var changes = [[lowKey, from], [highKey, to]]
        if (to > high) changes.reverse()    // the end in front moves first
        var stored = values
        changes.forEach(function (change) {
            if (stored[change[0]] !== change[1])
                CenterApi.setSettingJson(change[0], JSON.stringify(change[1]))
        })
    }

    radius: Theme.r(12)
    color: Theme.surface("surface_alt")
    border.color: Theme.c("border", "#3a3358")
    border.width: 1
    implicitHeight: row.implicitHeight + 20
    Layout.fillWidth: true

    component Word: Text {
        color: Theme.c("text_muted", "#a9a4d6")
        font.pixelSize: 12
    }
    component Minutes: ThemedSpinBox {
        from: Number(root.definition.minimum || 1)
        to: Number(root.definition.maximum || 240)
        Layout.preferredWidth: 96
    }

    RowLayout {
        id: row
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 10
        spacing: 8

        ColumnLayout {
            Layout.fillWidth: true
            Layout.rightMargin: 4
            spacing: 2
            Text {
                text: root.definition.label || ""
                color: Theme.c("text", "#f2f0ff")
                font.pixelSize: 13
                font.bold: true
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            Text {
                text: root.definition.description || ""
                color: Theme.c("text_muted", "#a9a4d6")
                font.pixelSize: 11
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
        Word { text: "De" }
        Minutes {
            objectName: "cat-walk-from"
            value: root.low
            Accessible.name: "Mínimo de minutos entre paseos"
            onValueModified: root.save(value, Math.max(value, root.high))
        }
        Word { text: "a" }
        Minutes {
            objectName: "cat-walk-to"
            value: root.high
            Accessible.name: "Máximo de minutos entre paseos"
            onValueModified: root.save(Math.min(value, root.low), value)
        }
        Word { text: root.definition.unit || "" }
    }
}
