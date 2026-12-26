import QtQuick
import theme 1.0

// The time of the chip. Each second hits it like the digits of the window
// (crono/TimeWheel.qml): the pair that changes takes the whole blow, the
// others only shake with it, and each blow comes from the other side.
Row {
    id: root
    property string text: ""
    property color color: Theme.c("text")
    property bool moves: true
    readonly property var parts: text.split(":")
    property var struck: []
    property var forces: []
    property int side: 1
    // The swing is back at 0 here, and what is left of it is under a pixel:
    // stopping saves the bar those frames.
    readonly property real calm: 0.6
    property real swing: calm
    readonly property real wave: swing >= calm ? 0 : Math.exp(-4.2 * swing) * Math.sin(swing * Math.PI * 5) * (1 - swing)

    function hit() {
        side = -side
        var before = struck
        forces = parts.map((part, i) => side * (part !== before[i] ? 34 : 9))
        struck = parts
        if (moves && Theme.animations) shake.restart()
    }
    onMovesChanged: if (!moves) { shake.stop(); swing = calm }
    Component.onCompleted: struck = parts
    NumberAnimation { id: shake; target: root; property: "swing"; from: 0; to: root.calm; duration: root.calm * Math.min(800, Theme.duration(650)) }

    Repeater {
        model: root.parts.length
        Row {
            id: pair
            required property int index
            Text {
                visible: pair.index > 0
                text: ":"; color: root.color
                font.pixelSize: 12; font.weight: Font.DemiBold
            }
            Text {
                id: digits
                text: root.parts[pair.index] || ""; color: root.color
                font.pixelSize: 12; font.weight: Font.DemiBold; font.features: ({ "tnum": 1 })
                // Hung from its upper part: from higher it would swing over the ":".
                transform: Rotation { origin.x: digits.width / 2; origin.y: digits.height * 0.35; angle: (root.forces[pair.index] || 0) * root.wave }
            }
        }
    }
}
