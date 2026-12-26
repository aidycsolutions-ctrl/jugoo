import QtQuick
import QtQuick.Controls
import theme 1.0

// Number to type or step, with Jugoo's colors.
SpinBox {
    id: spin
    editable: true
    contentItem: TextInput {
        text: spin.textFromValue(spin.value, spin.locale)
        color: Theme.c("text", "#f2f0ff")
        selectionColor: Theme.c("accent", "#8b5cf6")
        selectedTextColor: Theme.c("text", "#f2f0ff")
        horizontalAlignment: Qt.AlignHCenter
        readOnly: !spin.editable
        validator: spin.validator
        inputMethodHints: Qt.ImhFormattedNumbersOnly
    }
    background: Rectangle {
        radius: Theme.r(10)
        color: Theme.surface("surface")
        border.width: 1
        border.color: Theme.c("border", "#3a3358")
    }
}
