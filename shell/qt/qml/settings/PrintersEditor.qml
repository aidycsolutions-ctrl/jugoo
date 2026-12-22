import QtQuick
import QtQuick.Layouts
import theme 1.0
import Jugoo.Center 1.0
import "../components"

// Configuración → Impresoras. Lista las colas de CUPS y comparte el catálogo
// con otros PCs AidyCOS. El host es shell/qt/host/printers.py: cada acción
// responde al momento y printersChanged trae el resultado.
ColumnLayout {
    id: root
    property var info: ({ loaded: false, busy: false, printers: [] })
    property bool includeLocal: false
    readonly property bool busy: !!info.busy
    spacing: 10
    Layout.fillWidth: true

    function run(kind, options) {
        var raw = CenterApi.printersAction(kind, JSON.stringify(options || {}))
        if (raw)
            info = JSON.parse(raw)
    }
    function pickCatalog() {
        var raw = CenterApi.pickFile("Elegir catálogo de impresoras AidyCOS (shared-printers.json)")
        if (!raw)
            return
        var picked = JSON.parse(raw)
        if (picked.path)
            run("import_catalog", { path: picked.path })
    }

    Component.onCompleted: run("status")
    Connections {
        target: CenterApi
        function onPrintersChanged(json) { root.info = JSON.parse(json || "{}") }
    }

    // —— Impresoras de este PC ——
    Rectangle {
        Layout.fillWidth: true
        radius: Theme.r(12)
        color: Theme.surface("surface_alt")
        border.color: Theme.c("border", "#3a3358")
        border.width: 1
        implicitHeight: listContent.implicitHeight + 20

        ColumnLayout {
            id: listContent
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 10
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text {
                    Layout.fillWidth: true
                    text: "Impresoras de este PC"
                    color: Theme.c("text", "#f2f0ff")
                    font.pixelSize: 13
                    font.bold: true
                }
                ThemedButton {
                    objectName: "printers-refresh"
                    text: "Actualizar"
                    iconName: "view-refresh-symbolic"
                    enabled: !root.busy
                    onClicked: root.run("refresh")
                }
                ThemedButton {
                    objectName: "printers-manager"
                    text: "Abrir gestor"
                    iconName: "printer-symbolic"
                    primary: true
                    enabled: !root.busy
                    onClicked: root.run("manager")
                }
                ThemedButton {
                    objectName: "printers-web"
                    text: "CUPS web"
                    enabled: !root.busy
                    onClicked: root.run("web")
                }
            }
            Text {
                text: "Para añadir o configurar una impresora, usa «Abrir gestor»."
                color: Theme.c("text_muted", "#a9a4d6")
                font.pixelSize: 11
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }

            Text {
                visible: !!root.info.loaded && (root.info.printers || []).length === 0
                text: "Sin impresoras detectadas."
                color: Theme.c("text_muted", "#a9a4d6")
                font.pixelSize: 11
            }

            Repeater {
                model: root.info.printers || []
                delegate: Rectangle {
                    id: card
                    required property var modelData
                    Layout.fillWidth: true
                    objectName: "printer-" + modelData.name
                    radius: Theme.r(10)
                    color: Theme.surface("surface")
                    border.width: 1
                    border.color: modelData.is_default ? Theme.c("accent", "#8b5cf6") : Theme.c("border", "#3a3358")
                    implicitHeight: cardContent.implicitHeight + 16

                    ColumnLayout {
                        id: cardContent
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: 8
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Text {
                                Layout.fillWidth: true
                                text: card.modelData.name
                                      + (card.modelData.enabled ? "" : " (desactivada)")
                                      + (card.modelData.is_default ? " · Predeterminada" : "")
                                color: Theme.c("text", "#f2f0ff")
                                font.pixelSize: 12
                                font.bold: true
                                elide: Text.ElideRight
                            }
                            ThemedButton {
                                objectName: "default-" + card.modelData.name
                                visible: !card.modelData.is_default
                                text: "Usar por defecto"
                                enabled: !root.busy
                                onClicked: root.run("default", { name: card.modelData.name })
                            }
                            ThemedButton {
                                objectName: "toggle-" + card.modelData.name
                                text: card.modelData.enabled ? "Desactivar" : "Activar"
                                primary: !card.modelData.enabled
                                enabled: !root.busy
                                onClicked: root.run(card.modelData.enabled ? "disable" : "enable", { name: card.modelData.name })
                            }
                            ThemedButton {
                                objectName: "clear-" + card.modelData.name
                                text: "Vaciar cola"
                                enabled: !root.busy
                                onClicked: root.run("clear", { name: card.modelData.name })
                            }
                        }
                        Text {
                            Layout.fillWidth: true
                            text: card.modelData.detail || ""
                            color: Theme.c("text_muted", "#a9a4d6")
                            font.pixelSize: 11
                            wrapMode: Text.WrapAnywhere
                        }
                    }
                }
            }
        }
    }

    // —— Compartir entre PCs AidyCOS ——
    Rectangle {
        Layout.fillWidth: true
        radius: Theme.r(12)
        color: Theme.surface("surface_alt")
        border.color: Theme.c("border", "#3a3358")
        border.width: 1
        implicitHeight: shareContent.implicitHeight + 20

        ColumnLayout {
            id: shareContent
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 10
            spacing: 8

            Text {
                text: "Compartir con otros PCs AidyCOS"
                color: Theme.c("text", "#f2f0ff")
                font.pixelSize: 13
                font.bold: true
            }
            Text {
                text: "En el PC que tiene las impresoras, pulsa «Compartir con otros PCs». Los demás las reciben solas al actualizar AidyCOS, o al pulsar «Aplicar catálogo»."
                color: Theme.c("text_muted", "#a9a4d6")
                font.pixelSize: 11
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                ThemedButton {
                    objectName: "printers-publish"
                    text: "Compartir con otros PCs"
                    enabled: !root.busy
                    onClicked: root.run("publish", { include_local: root.includeLocal })
                }
                ThemedButton {
                    objectName: "printers-apply"
                    text: "Aplicar catálogo"
                    enabled: !root.busy
                    onClicked: root.run("apply_catalog")
                }
                ThemedButton {
                    objectName: "printers-pick"
                    text: "Elegir JSON…"
                    enabled: !root.busy
                    onClicked: root.pickCatalog()
                }
                ThemedButton {
                    objectName: "printers-share-local"
                    text: "Compartir locales en LAN"
                    enabled: !root.busy
                    onClicked: {
                        root.includeLocal = true
                        root.run("share_local")
                    }
                }
            }
            ThemedCheckBox {
                objectName: "printers-include-local"
                text: "Incluir locales (USB) a través de este PC"
                checked: root.includeLocal
                onToggled: root.includeLocal = checked
            }
        }
    }

    Text {
        objectName: "printers-status"
        Layout.fillWidth: true
        visible: text.length > 0
        text: root.info.message || ""
        wrapMode: Text.WordWrap
        font.pixelSize: 11
        color: root.info.ok === false ? Theme.c("error", "#f87171")
                                      : Theme.c("text_muted", "#a9a4d6")
    }
}
