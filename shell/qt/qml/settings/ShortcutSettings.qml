import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import theme 1.0
import Jugoo.Center 1.0
import "../components"

Item {
    id: root
    implicitWidth: 520
    implicitHeight: 500
    property var shortcuts: []
    property var activeBinds: []
    property string editingId: ""
    property string message: ""

    function reload() {
        try {
            var data = JSON.parse(CenterApi.shortcutsJson || "{}")
            shortcuts = data.shortcuts || []
            activeBinds = data.active_binds || []
        } catch (e) { shortcuts = []; activeBinds = [] }
    }
    function beginEdit(item) {
        editingId = item ? item.id : ""
        appId.text = item ? item.app_id : ""
        appName.text = item ? item.app_name : ""
        keyField.text = item ? item.key : ""
        var mods = item ? item.mods || [] : []
        superMod.checked = mods.indexOf("SUPER") >= 0
        ctrlMod.checked = mods.indexOf("CTRL") >= 0
        altMod.checked = mods.indexOf("ALT") >= 0
        shiftMod.checked = mods.indexOf("SHIFT") >= 0
        message = ""
    }
    function save() {
        var mods = []
        if (superMod.checked) mods.push("SUPER")
        if (ctrlMod.checked) mods.push("CTRL")
        if (altMod.checked) mods.push("ALT")
        if (shiftMod.checked) mods.push("SHIFT")
        var result = CenterApi.saveUserShortcut(editingId, appId.text, appName.text,
                                                mods.join(" "), keyField.text)
        if (result === "ok") { message = "Atajo guardado y aplicado."; beginEdit(null) }
        else message = result
    }

    Connections {
        target: CenterApi
        function onShortcutsJsonChanged() { root.reload() }
    }
    Component.onCompleted: CenterApi.refreshShortcuts()

    ColumnLayout {
        anchors.fill: parent
        spacing: 10
        Text { text: "Atajos personalizados"; color: Theme.c("text"); font.pixelSize: 18; font.bold: true }
        Text {
            Layout.fillWidth: true
            text: "Atajos del sistema y atajos personalizados. Los personalizados se guardan y se aplican en Hyprland."
            color: Theme.c("text_muted"); font.pixelSize: 12; wrapMode: Text.WordWrap
        }
        Rectangle {
            Layout.fillWidth: true; implicitHeight: builtins.implicitHeight + 18
            radius: Theme.r(10); color: Theme.surface("surface_alt"); border.color: Theme.c("border"); border.width: 1
            ColumnLayout {
                id: builtins; anchors.fill: parent; anchors.margins: 9; spacing: 5
                Text { text: "Atajos activos de Hyprland · " + root.activeBinds.length; color: Theme.c("text"); font.bold: true }
                Repeater {
                    model: root.activeBinds
                    delegate: Text {
                        required property var modelData
                        Layout.fillWidth: true
                        text: (modelData.keys || "") + "   ·   " + (modelData.description || "Atajo de Hyprland")
                        color: Theme.c("text_muted"); font.pixelSize: 11; elide: Text.ElideRight
                        ToolTip.visible: bindHover.hovered
                        ToolTip.text: (modelData.keys || "") + " · " + (modelData.description || "") + (modelData.note ? "\n" + modelData.note : "")
                        HoverHandler { id: bindHover }
                    }
                }
                Text { visible: root.activeBinds.length === 0; text: "No se pudieron leer los binds activos de Hyprland."; color: Theme.c("warning"); font.pixelSize: 11 }
            }
        }
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true; radius: Theme.r(10)
            color: Theme.surface("surface"); border.color: Theme.c("border"); border.width: 1
            Flickable {
                anchors.fill: parent; anchors.margins: 8; clip: true
                contentHeight: shortcutColumn.implicitHeight
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                ColumnLayout {
                    id: shortcutColumn; width: parent.width; spacing: 7
                    Repeater {
                        model: root.shortcuts
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true; implicitHeight: 48; radius: Theme.r(8)
                            color: Theme.surface("surface_alt")
                            RowLayout {
                                anchors.fill: parent; anchors.margins: 7; spacing: 8
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 1
                                    Text { text: modelData.app_name || modelData.app_id; color: Theme.c("text"); font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true }
                                    Text { text: (modelData.keys_display || "") + "  ·  " + (modelData.app_id || ""); color: Theme.c("text_muted"); font.pixelSize: 10; elide: Text.ElideRight; Layout.fillWidth: true }
                                }
                                Button { text: "Editar"; onClicked: root.beginEdit(modelData) }
                                Button { text: "Borrar"; onClicked: { var result = CenterApi.deleteUserShortcut(modelData.id); root.message = result === "ok" ? "Atajo borrado." : result } }
                            }
                        }
                    }
                    Text {
                        visible: root.shortcuts.length === 0
                        text: "Todavía no has creado atajos personalizados."
                        color: Theme.c("text_muted"); Layout.fillWidth: true
                    }
                }
            }
        }
        Rectangle {
            Layout.fillWidth: true; implicitHeight: editor.implicitHeight + 18
            radius: Theme.r(10); color: Theme.surface("surface_alt"); border.color: Theme.c("border"); border.width: 1
            ColumnLayout {
                id: editor; anchors.fill: parent; anchors.margins: 9; spacing: 6
                Text { text: root.editingId ? "Editar atajo" : "Añadir atajo"; color: Theme.c("text"); font.bold: true }
                RowLayout {
                    Layout.fillWidth: true
                    ThemedField { id: appName; Layout.fillWidth: true; placeholderText: "Nombre de la aplicación" }
                    ThemedField { id: appId; Layout.fillWidth: true; placeholderText: "ID de aplicación (p. ej. firefox-esr)" }
                }
                RowLayout {
                    Layout.fillWidth: true
                    CheckBox { id: superMod; text: "Super" }
                    CheckBox { id: ctrlMod; text: "Ctrl" }
                    CheckBox { id: altMod; text: "Alt" }
                    CheckBox { id: shiftMod; text: "Shift" }
                    ThemedField { id: keyField; Layout.fillWidth: true; placeholderText: "Tecla (p. ej. B, F5, Return)" }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Text { Layout.fillWidth: true; text: root.message; color: root.message.indexOf("guardado") >= 0 || root.message.indexOf("borrado") >= 0 ? Theme.c("success") : Theme.c("warning"); wrapMode: Text.WordWrap; font.pixelSize: 11 }
                    Button { text: "Limpiar"; onClicked: root.beginEdit(null) }
                    Button { text: "Guardar"; onClicked: root.save() }
                }
            }
        }
    }
}
