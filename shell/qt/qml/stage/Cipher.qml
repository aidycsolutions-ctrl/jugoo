import QtQuick
import theme 1.0
import stage 1.0

// The usual way out of AidyC's space (Eden.qml): a C comes up, a line goes down it
// and what was painted turns out to be code; it holds its breath and blows up, and
// what is left of it rains down the screen, always other numbers and letters.
Item {
    id: root
    property real u: 0              // the clock of the way out
    property bool on: false
    readonly property real h: height
    readonly property real bang: 0.36
    readonly property string signs: "0123456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    readonly property point heart: Qt.point(width / 2, h * 0.5)
    readonly property real cell: h * 0.0225
    readonly property real wide: h * 0.36       // the C, with its outline
    readonly property real read: Stage.part(u, 0.1, 0.25)       // how far down the line is
    readonly property real breath: Stage.part(u, 0.26, bang)    // it shrinks before it blows up
    readonly property real blown: Stage.part(u, bang, 1)
    readonly property bool white: blown > 0 && blown < 0.08
    visible: on

    // The luck of each time: nothing of it is the same twice. It is dealt when the
    // one before ends, so that the texts are already written when it starts.
    property var luck: []
    function deal() {
        var all = []
        for (var k = 0; k < 400; ++k) all.push(Math.random())
        luck = all
    }
    onOnChanged: if (!on) deal()
    Component.onCompleted: deal()
    function dice(n) { return luck.length ? luck[n % luck.length] : 0 }
    function sign(n) { return signs.charAt(Math.floor(dice(n) * signs.length)) }

    Rectangle { anchors.fill: parent; color: "#010a05"; opacity: 0.7 * Stage.part(root.u, 0, 0.1) * (1 - Stage.part(root.u, 0.62, 0.95)) }

    // ---- The rain: from the middle out, as the blast reaches it.
    // A column is four texts, from the tail to its head: a colour for each sign
    // would be four hundred things to draw.
    readonly property var parts: [{from: 0, size: 5, ink: "#4000d84a"}, {from: 5, size: 4, ink: "#9000d84a"}, {from: 9, size: 3, ink: "#33ff77"}, {from: 12, size: 1, ink: "#e6ffee"}]
    Repeater {
        model: 32
        Item {
            id: drop
            required property int index
            readonly property real near: 0.7 + 0.6 * root.dice(index + 310)
            readonly property real starts: root.bang + 0.02 + 0.2 * Math.abs(place - 0.5) + 0.1 * root.dice(index + 240)
            readonly property real place: (index + 0.2 + 0.6 * root.dice(index + 200)) / 32
            readonly property real k: Stage.part(root.u, starts, starts + 0.44)
            readonly property int row: Math.max(1, Math.round(root.cell * 1.35 * near))
            visible: k > 0 && k < 1
            x: place * root.width
            y: Stage.mix(-0.75, 0.85 + 0.3 * near, k) * root.h * (0.75 + 0.25 * near)
            opacity: Math.min(1, near) * (1 - Stage.part(k, 0.72, 1))
            Repeater {
                model: root.parts
                Text {
                    required property var modelData
                    x: -width / 2; y: modelData.from * drop.row
                    color: modelData.ink
                    textFormat: Text.PlainText
                    horizontalAlignment: Text.AlignHCenter
                    lineHeightMode: Text.FixedHeight; lineHeight: drop.row
                    font.family: "monospace"; font.weight: Font.Bold
                    font.pixelSize: Math.max(1, Math.round(root.cell * 1.2 * drop.near))
                    text: {
                        var all = []
                        for (var n = 0; n < modelData.size; ++n) all.push(root.sign(drop.index * 17 + (modelData.from + n) * 5))
                        return all.join("\n")
                    }
                }
            }
        }
    }

    // ---- The blast.
    Image {
        readonly property real k: Stage.part(root.u, root.bang - 0.05, root.bang + 0.24)
        source: "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><defs><radialGradient id="g"><stop offset="0" stop-color="#f2fff6"/>'
            + '<stop offset="0.25" stop-color="#7dffab" stop-opacity="0.8"/><stop offset="1" stop-color="#00c23c" stop-opacity="0"/></radialGradient></defs><circle cx="100" cy="100" r="100" fill="url(#g)"/></svg>')
        sourceSize: Qt.size(256, 256)
        asynchronous: true
        width: root.h * 1.3; height: width
        x: root.heart.x - width / 2; y: root.heart.y - height / 2
        visible: k > 0 && k < 1
        scale: 0.15 + 0.85 * Stage.soft(k)
        opacity: Math.min(1, k * 6) * (1 - k)
    }
    Rectangle {
        readonly property real k: Stage.part(root.u, root.bang, root.bang + 0.26)
        width: root.h * (0.3 + 1.5 * Stage.soft(k)); height: width; radius: width / 2
        x: root.heart.x - width / 2; y: root.heart.y - height / 2
        color: "transparent"; border.color: "#8dffb4"; border.width: Math.max(1, root.h * 0.016 * (1 - k))
        visible: k > 0 && k < 1
        opacity: 0.8 * (1 - k)
    }

    // ---- The C. Its signs, in a grid: where the letter is painted.
    readonly property var cells: {
        var all = []
        for (var j = -8; j <= 8; ++j)
            for (var i = -8; i <= 8; ++i) {
                var far = Math.hypot(i, j), way = Math.abs(Math.atan2(j, i))
                if (far > 4.3 && far < 7.9 && way > 0.74) all.push({i: i, j: j})
            }
        return all
    }
    Item {
        id: letter
        x: root.heart.x; y: root.heart.y
        readonly property real shake: root.h * 0.007 * root.breath * (root.blown > 0 ? 0 : 1)
        transform: Translate { x: letter.shake * Math.sin(root.u * 310); y: letter.shake * Math.cos(root.u * 370) }
        scale: Stage.spring(Stage.part(root.u, 0, 0.1)) * (1 - 0.2 * root.breath * root.breath * (1 - Stage.part(root.blown, 0, 0.03)))
        Item {      // what is still painted, under the line
            x: -root.wide / 2; width: root.wide
            y: root.wide * (root.read - 0.5); height: root.wide * (1 - root.read)
            clip: true
            visible: root.read < 1
            Image {
                y: -root.wide * root.read
                width: root.wide; height: width
                sourceSize: Qt.size(Math.ceil(root.wide), Math.ceil(root.wide))
                asynchronous: true
                source: "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-100 -100 200 200"><defs><linearGradient id="c" gradientUnits="userSpaceOnUse" x1="0" y1="-95" x2="0" y2="95">'
                    + '<stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#bdf4ff"/></linearGradient></defs><g fill="none"><path stroke="#07303c" stroke-width="54" d="M53.5 -45.7A70.4 70.4 0 1 0 53.5 45.7"/>'
                    + '<path stroke="url(#c)" stroke-width="40" d="M48.8 -50.7A70.4 70.4 0 1 0 48.8 50.7"/></g></svg>')
            }
        }
        Rectangle {
            visible: root.read > 0 && root.read < 1
            width: root.wide * 1.15; height: Math.max(2, root.h * 0.005)
            x: -width / 2; y: root.wide * (root.read - 0.5) - height / 2
            color: "#b9ffd0"
            Rectangle { anchors.centerIn: parent; width: parent.width; height: parent.height * 5; color: "#00ff66"; opacity: 0.3 }
        }
        Repeater {
            model: root.cells
            Text {
                id: bit
                required property int index
                required property var modelData
                readonly property real row: modelData.j + 8 - 16 * root.read     // from the line, in signs
                readonly property real px: modelData.i * root.cell * 0.97
                readonly property real py: modelData.j * root.cell * 0.97
                // What does not change is worked out only once: there are a hundred of them.
                readonly property real way: Math.atan2(py, px) + 0.7 * (root.dice(index) - 0.5)
                readonly property real force: root.h * 0.85 * (0.2 + 0.8 * root.dice(index + 130))
                readonly property real flyX: Math.cos(way) * force * 1.25
                readonly property real flyY: Math.sin(way) * force * 0.8
                readonly property real haste: 1 + 0.35 * root.dice(index + 60)
                readonly property real close: 3.2 * Math.pow(root.dice(index + 170), 3)    // some come at whoever is looking
                readonly property real spin: 260 * (root.dice(index + 90) - 0.5)
                readonly property real late: root.dice(index + 20)
                readonly property color ink: root.dice(index + 40) < 0.3 ? "#9dffbe" : root.dice(index + 40) < 0.7 ? "#1fff6a" : "#00c945"
                readonly property real k: Math.min(1, root.blown * haste)
                readonly property real out: Stage.soft(k)
                visible: row <= 0 && k < 1
                x: px + flyX * out - width / 2
                y: py + flyY * out + root.h * 0.5 * k * k - height / 2
                scale: 1 + close * k
                rotation: spin * k
                opacity: 1 - Stage.part(k, 0.5, 1)
                color: root.white || root.read < 1 && row > -2 ? "#eafff0" : ink
                font.family: "monospace"; font.weight: Font.Black
                font.pixelSize: Math.max(1, Math.round(root.cell * 1.12))
                text: root.sign(index * 7 + Math.floor(root.u * 11 + late) * 31)
            }
        }
    }
}
