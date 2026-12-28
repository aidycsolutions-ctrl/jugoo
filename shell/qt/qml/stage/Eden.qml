import QtQuick
import QtQuick.Shapes
import theme 1.0
import stage 1.0

// AidyC's own space (special:aidyc). To come in, an A comes down in a shaft of
// light, with its halo, and opens its wings: the gust clears the light and AidyC
// is there. To leave, a C blows up into code (Cipher.qml). Once in a blue moon it is
// a snake that comes in, curls up into a C and swallows the A: it is seen going
// down its body, and the snake leaves with the halo on.
// The space is over the others and it goes away at once: here nothing waits.
Curtain {
    id: root
    ms: 760; msOut: snake ? 1050 : 950
    // A hidden surprise: it is rolled each time, and no setting changes it.
    property real odds: 0.0001      // 0.01 %, one in 10,000
    property bool snake: false
    onBusyChanged: if (busy && out) { snake = Math.random() < odds; used = true }
    full: 0.3       // all is light
    shut: 0.1
    readonly property real h: height
    readonly property color line: "#07303c"

    // ---- The pictures: drawn once, then they only move.
    function svg(box, body) {
        return "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="' + box + '">' + body + '</svg>')
    }
    function shades(id, from, to) {
        return '<defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + from + '"/><stop offset="1" stop-color="' + to + '"/></linearGradient></defs>'
    }
    readonly property string letterArt: svg("0 0 200 200", shades("a", "#ffffff", "#bdf4ff")
        + '<path fill="url(#a)" fill-rule="evenodd" stroke="#07303c" stroke-width="9" stroke-linejoin="round" d="M76 10H124L192 190H143L131 154H69L57 190H8ZM100 62L83 114H117Z"/>'
        + '<path fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round" d="M80 20L24 170"/>')
    readonly property string haloArt: svg("0 0 160 60", '<ellipse cx="80" cy="30" rx="68" ry="19" fill="none" stroke="#a8690a" stroke-width="16"/>'
        + '<ellipse cx="80" cy="30" rx="68" ry="19" fill="none" stroke="#ffd45e" stroke-width="10"/><path d="M22 22A68 19 0 0 1 112 13" fill="none" stroke="#fffbe0" stroke-width="4" stroke-linecap="round"/>')
    readonly property string glowArt: svg("0 0 200 200", '<defs><radialGradient id="g"><stop offset="0" stop-color="#fffbe8" stop-opacity="0.95"/><stop offset="0.35" stop-color="#ffe9a8" stop-opacity="0.5"/>'
        + '<stop offset="1" stop-color="#7fe9ff" stop-opacity="0"/></radialGradient></defs><circle cx="100" cy="100" r="100" fill="url(#g)"/>')
    readonly property string featherArt: svg("0 0 120 40", shades("f", "#ffffff", "#c3f1fb")
        + '<path fill="url(#f)" stroke="#4aa9c4" stroke-width="2.5" stroke-linejoin="round" d="M2 20C18 4 78 -2 118 23C92 38 28 40 2 20Z"/><path fill="none" stroke="#9adcec" stroke-width="2" d="M4 20Q60 14 106 23"/>')
    readonly property string upperArt: svg("-60 -80 220 120", shades("u", "#17c8c4", "#0a8f98")
        + '<path fill="#ffffff" stroke="#07303c" stroke-width="3" stroke-linejoin="round" d="M96 -4L118 -4L104 34Z"/>'
        + '<path fill="url(#u)" stroke="#07303c" stroke-width="6" stroke-linejoin="round" d="M-54 2C-62 -48 -22 -66 18 -62C74 -58 134 -44 150 -16C156 -4 148 2 138 1L0 4Z"/>'
        + '<path fill="none" stroke="#7ff6f2" stroke-width="7" stroke-linecap="round" d="M-36 -36Q-14 -52 14 -51"/><circle cx="134" cy="-20" r="4" fill="#07303c"/>'
        + '<ellipse cx="54" cy="-32" rx="17" ry="14" fill="#ffd21f" stroke="#07303c" stroke-width="4"/><ellipse cx="58" cy="-32" rx="4" ry="12" fill="#07303c"/>'
        + '<path fill="none" stroke="#07303c" stroke-width="8" stroke-linecap="round" d="M30 -52L78 -40"/>')
    readonly property string lowerArt: svg("-60 -40 220 100", shades("l", "#5fe6e0", "#c9fbf4")
        + '<path fill="url(#l)" stroke="#07303c" stroke-width="6" stroke-linejoin="round" d="M-54 -2C-52 36 -10 42 22 38C74 33 124 24 138 8C142 0 134 -3 126 -1L0 -4Z"/>'
        + '<path fill="#ffffff" stroke="#07303c" stroke-width="3" stroke-linejoin="round" d="M100 1L114 0L108 -18Z"/>')
    readonly property string tongueArt: svg("0 0 100 40", '<path fill="none" stroke="#ff3f6e" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" d="M4 20Q30 10 62 20L94 7M62 20L94 34"/>')
    readonly property size letterSharp: Qt.size(Math.ceil(h * 0.28), Math.ceil(h * 0.28))
    readonly property size featherSharp: Qt.size(Math.ceil(h * 0.27), Math.ceil(h * 0.09))
    component Art: Image {      // `sourceSize` never follows a size that moves: it would be drawn again each time
        asynchronous: true
        smooth: true; mipmap: true
    }
    // By a point of the picture (in its own units, `ox` `oy`), which stays at `px` `py`.
    component Piece: Item {
        id: piece
        property alias source: art.source
        property real px: 0
        property real py: 0
        property real ox: 0
        property real oy: 0
        property real wide: 100     // its units
        property real tall: 100
        property real unit: 1       // px of each one
        x: px; y: py
        Art { id: art; width: piece.wide * piece.unit; height: piece.tall * piece.unit; sourceSize: Qt.size(Math.ceil(width), Math.ceil(height)); x: -piece.ox * piece.unit; y: -piece.oy * piece.unit }
    }

    // ---- The A.
    readonly property bool rises: busy && !out
    readonly property bool falls: busy && out && snake
    readonly property bool cast: rises || falls     // the A is in it
    readonly property real land: Stage.part(t, 0.03, 0.4)
    readonly property real up: Stage.part(t, 0.66, 1)
    readonly property real spread: out ? 0.45 + 0.4 * Math.abs(Math.sin(u * 46)) * Stage.part(u, 0.1, 0.24)
                                       : Stage.spring(Stage.part(t, 0.27, 0.5)) * (1 - 0.4 * Math.sin(Math.PI * Stage.part(t, 0.64, 0.9)))
    readonly property real gulp: Stage.part(u, 0.425, 0.5)
    readonly property real fear: out ? Stage.part(u, 0.1, 0.3) : 0
    readonly property point stand: Qt.point(width / 2, h * 0.52)    // the middle of the A
    readonly property real letterX: stand.x + (out ? h * 0.006 * fear * Math.sin(u * 190) + gulp * (throat.x - stand.x) : 0)
    readonly property real letterY: out ? stand.y - h * 0.02 * fear + gulp * (throat.y - stand.y + h * 0.02)
                                        : stand.y - h * 0.86 * (1 - Stage.soft(land)) + h * 0.03 * Math.sin(Math.PI * Stage.part(t, 0.3, 0.52)) - h * 0.16 * up * up
    readonly property real letterSize: out ? Stage.spring(Stage.part(u, 0, 0.09)) * (1 - 0.82 * gulp) : 1
    readonly property real letterSeen: out ? (gulp < 1 ? 1 : 0) : 1 - Stage.part(up, 0.3, 0.95)

    // ---- The way in: the light.
    // A shaft from above that opens until it is all there is...
    readonly property real shaft: Math.pow(Stage.part(t, 0, full), 1.7)
    // ...and the hole the wings blow in it, with rays.
    readonly property real clear: Math.pow(Stage.part(t, 0.36, 0.68), 1.6)
    function burst(more) {
        var all = [], reach = Math.hypot(width, height) * 0.62 * clear + more
        for (var k = 0; k <= 128; ++k) {
            var way = 2 * Math.PI * k / 128, far = reach * (1 + 0.07 * Math.cos(16 * way + 3 * t))
            all.push(Qt.point(stand.x + Math.cos(way) * far, stand.y + Math.sin(way) * far))
        }
        return all
    }
    readonly property var sky: {
        if (!rises || clear >= 1) return []
        var top = width * (0.02 + 0.6 * shaft), low = width * (0.05 + 0.75 * shaft)
        var all = [[Qt.point(width / 2 - top, -2), Qt.point(width / 2 + top, -2), Qt.point(width / 2 + low, height + 2), Qt.point(width / 2 - low, height + 2), Qt.point(width / 2 - top, -2)]]
        return clear > 0 ? all.concat([burst(0)]) : all
    }
    Shape {
        visible: root.rises && root.clear < 1
        ShapePath {
            strokeWidth: -1
            fillRule: ShapePath.OddEvenFill
            fillGradient: LinearGradient {
                x1: 0; y1: 0; x2: 0; y2: root.height
                GradientStop { position: 0; color: "#fff4cf" }
                GradientStop { position: 0.3; color: "#9fe9f5" }
                GradientStop { position: 0.75; color: "#1c8fb0" }
                GradientStop { position: 1; color: "#0b4a66" }
            }
            PathMultiline { paths: root.sky }
        }
    }
    Shape {     // the edge of the hole
        visible: root.rises && root.clear > 0 && root.clear < 1
        opacity: 1 - root.clear
        ShapePath { strokeWidth: root.h * 0.014; strokeColor: "#fffbe6"; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; PathMultiline { paths: root.rises && root.clear > 0 ? [root.burst(0)] : [] } }
    }
    Repeater {      // the rays that turn behind the A
        model: root.rises ? 9 : 0
        Rectangle {
            required property int index
            readonly property real way: index * 40 + 30 * root.t
            width: root.h * (0.05 + 0.03 * (index % 3)); height: root.h * 0.95
            x: root.letterX - width / 2; y: root.letterY
            transformOrigin: Item.Top
            rotation: way
            opacity: 0.3 * Stage.part(root.t, 0.12, 0.34) * (1 - Stage.part(root.t, 0.5, 0.78))
            gradient: Gradient {
                GradientStop { position: 0; color: "#fff8dc" }
                GradientStop { position: 1; color: "#00fff8dc" }
            }
        }
    }

    // ---- The way out, nearly always.
    // It has a hundred texts: they are made once AidyC has been opened, little by
    // little, and at once only if it is left before they are ready.
    property bool used: false
    onArrived: used = true
    Loader {
        anchors.fill: parent
        active: root.used
        asynchronous: !root.out
        sourceComponent: Cipher { objectName: "cipher"; u: root.u; on: root.busy && root.out && !root.snake }
    }

    // ---- The other one: what it is seen against.
    Rectangle {
        anchors.fill: parent
        visible: root.falls
        color: "#041319"
        opacity: 0.62 * Stage.part(root.u, 0, 0.08) * (1 - Stage.part(root.u, 0.56, 0.8))
    }

    // ---- The angel: the light it gives, wings, letter and halo.
    Art {
        source: root.glowArt; sourceSize: Qt.size(256, 256)
        width: root.h * 1.15; height: width
        x: root.letterX - width / 2; y: root.letterY - height / 2
        visible: root.cast
        opacity: root.out ? 0.35 * Stage.part(root.u, 0, 0.1) * (1 - root.gulp) : root.letterSeen * Stage.part(root.t, 0.04, 0.2)
        scale: root.out ? 0.7 : 0.7 + 0.3 * root.spread
    }
    Item {      // the mouth, behind the A it is swallowing
        visible: root.falls
        x: root.onHead(0, 0).x; y: root.onHead(0, 0).y
        rotation: root.aim * 180 / Math.PI
        Shape {
            visible: root.gape > 0
            ShapePath {
                strokeWidth: root.unit * 6; strokeColor: root.line; fillColor: "#8c1740"; joinStyle: ShapePath.RoundJoin
                PathPolyline {
                    path: [-1, -0.5, 0, 0.5, 1].map(function(w) {
                        var way = w * 0.86 * root.gape, far = root.unit * (112 - 34 * (1 - Math.abs(w)))
                        return Qt.point(far * Math.cos(way), far * Math.sin(way))
                    }).concat([Qt.point(-30 * root.unit, 0), Qt.point(root.unit * 112 * Math.cos(0.86 * root.gape), -root.unit * 112 * Math.sin(0.86 * root.gape))])
                }
            }
        }
    }
    Item {
        id: angel
        x: root.letterX; y: root.letterY
        visible: root.cast && root.letterSeen > 0
        opacity: root.letterSeen
        scale: root.letterSize * (1 + 0.06 * (root.out ? 0 : root.up))
        rotation: root.out ? 26 * root.gulp + 2 * root.fear * Math.sin(root.u * 150) : 0
        Repeater {
            model: 2
            Item {
                id: wing
                required property int index
                x: (index ? 1 : -1) * root.h * 0.05; y: -root.h * 0.015
                transform: Scale { xScale: wing.index ? 1 : -1 }
                Repeater {      // from the longest ones, behind, to the down of the shoulder
                    model: 17
                    Art {
                        required property int index
                        readonly property int row: index < 7 ? 0 : index < 13 ? 1 : 2
                        readonly property int place: row === 0 ? index : row === 1 ? index - 7 : index - 13
                        readonly property real along: 1 - place / [6, 5, 3][row]    // 1: the tip of the wing
                        readonly property real arm: along * root.spread
                        source: root.featherArt; sourceSize: root.featherSharp
                        width: root.h * [0.15 + 0.13 * along, 0.12 + 0.07 * along, 0.085 + 0.03 * along][row] * (0.7 + 0.3 * root.spread)
                        height: root.h * [0.05, 0.046, 0.042][row]
                        // The arm goes up and out; closed, they trail above it as it comes down.
                        x: root.h * (0.17 - 0.012 * row) * arm
                        y: -root.h * 0.14 * Math.sin(arm * 1.9) - height / 2
                        transformOrigin: Item.Left
                        rotation: Stage.mix(-66 - 16 * along, 62 - 104 * along + 6 * row, root.spread)
                    }
                }
            }
        }
        Art { source: root.letterArt; sourceSize: root.letterSharp; width: root.h * 0.27; height: width; x: -width / 2; y: -height / 2 }
    }
    Piece {     // it stays in the air when the A is gone, and falls on who ate it
        id: halo
        readonly property real drop: Stage.part(root.u, 0.52, 0.63)
        readonly property point crown: root.onHead(-6, -78)
        source: root.haloArt
        visible: root.cast
        wide: 160; tall: 60; ox: 80; oy: 30
        unit: root.h * 0.001
        px: root.out ? Stage.mix(root.stand.x, crown.x, Stage.wave(drop)) : root.letterX
        py: root.out ? Stage.mix(root.stand.y - root.h * 0.185, crown.y, drop * drop) - root.h * 0.07 * Math.sin(Math.PI * drop)
                     : root.letterY - root.h * (0.185 + 0.05 * (1 - Stage.spring(Stage.part(root.t, 0.2, 0.46))))
        rotation: root.out ? drop * (root.aim * 180 / Math.PI - 14) + 360 * Stage.wave(drop) : 5 * Math.sin(root.t * 9)
        opacity: root.out ? Stage.part(root.u, 0, 0.06) : root.letterSeen
        z: 3
    }
    function chance(n) { var v = Math.sin(n * 127.1 + 11.7) * 43758.5453; return v - Math.floor(v) }
    Repeater {      // the feathers that come off: with the gust, and with the bite
        model: root.cast ? 12 : 0
        Art {
            required property int index
            readonly property real k: root.out ? Stage.part(root.u, 0.46, 0.8) : Stage.part(root.t, 0.38 + 0.08 * root.chance(index), 1)
            readonly property real way: 2 * Math.PI * (index + root.chance(index + 20)) / 12
            readonly property real far: root.h * (root.out ? 0.1 + 0.16 * root.chance(index + 5) : 0.22 + 0.42 * root.chance(index + 5)) * Stage.soft(k)
            source: root.featherArt; sourceSize: root.featherSharp
            visible: k > 0 && k < 1
            width: root.h * (0.045 + 0.03 * root.chance(index + 9)); height: width / 3
            x: root.stand.x + Math.cos(way) * far * 1.35 + root.h * 0.025 * Math.sin(9 * k + index) - width / 2
            y: root.stand.y + Math.sin(way) * far + root.h * 0.16 * k * k
            rotation: way * 180 / Math.PI + 90 * Math.sin(5 * k + index)
            opacity: 1 - Stage.part(k, 0.55, 1)
            z: 2
        }
    }

    // ---- The snake. `s` goes along its way: a line that comes up from below,
    // the C (0 at its lowest point, going up by the left) and a line that leaves
    // over the top: like this it is never belly up. Its body takes up `size` of it, behind the head.
    readonly property real ring: h * 0.25
    readonly property real size: ring * 4.36
    readonly property real curled: ring * 3.75
    readonly property real coil: Stage.wave(Stage.part(u, 0.18, 0.34))
    readonly property real uncoil: Stage.wave(Stage.part(u, 0.76, 0.86))
    readonly property real head: Stage.mix(Math.PI / 2 * ring - h * 0.72, curled, 1 - Math.pow(1 - Stage.part(u, 0.02, 0.35), 1.8))
                                 + (width * 0.5 + h * 0.2 + size) * Math.pow(Stage.part(u, 0.77, 1), 1.7)
    readonly property real strike: Stage.quick(Stage.part(u, 0.385, 0.45)) * (1 - Stage.wave(Stage.part(u, 0.5, 0.64))) - 0.22 * Math.sin(Math.PI * Stage.part(u, 0.3, 0.39))
    readonly property real gape: Stage.part(u, 0.31, 0.4) * (1 - Stage.part(u, 0.47, 0.51))
    // While it eats it is at the left of the A; then it has the middle for itself.
    readonly property point heart: Qt.point(stand.x - h * 0.37 * (1 - Stage.wave(Stage.part(u, 0.54, 0.72))), stand.y - h * 0.02)
    function track(s) {
        var way = Math.PI / 2 + s / ring, x = heart.x + ring * Math.cos(way), y = heart.y + ring * Math.sin(way)
        function swing(far) { return h * 0.045 * Math.sin(far / h * 9) * Math.min(1, far / h / 0.3) }
        var under = Math.PI / 2 * ring - s
        if (under > 0) return Qt.point(Stage.mix(heart.x - ring - swing(under), x, coil), Stage.mix(heart.y + under, y, coil))
        var over = s - Math.PI * ring
        if (over > 0) return Qt.point(Stage.mix(x, heart.x + over, uncoil), Stage.mix(y, heart.y - ring + swing(over), uncoil))
        return Qt.point(x, y)
    }
    readonly property int joints: 52
    readonly property var spine: {      // from the head (0) to the tail
        var all = []
        if (!falls) return all
        for (var k = 0; k <= joints; ++k) {
            var q = k / joints, at = track(head - q * size), neck = Math.pow(Math.max(0, 1 - q / 0.4), 1.6) * strike
            all.push(Qt.point(at.x + h * 0.15 * neck, at.y + h * 0.16 * neck))
        }
        return all
    }
    readonly property bool made: spine.length > 0
    readonly property point nape: made ? spine[0] : Qt.point(0, 0)
    readonly property real aim: made ? Math.atan2(spine[0].y - spine[2].y, spine[0].x - spine[2].x) : 0
    readonly property real unit: h * 0.00136                // px of each unit of the head
    function onHead(x, y) {
        return Qt.point(nape.x + unit * (Math.cos(aim) * (x + 34) - Math.sin(aim) * y), nape.y + unit * (Math.sin(aim) * (x + 34) + Math.cos(aim) * y))
    }
    readonly property point throat: onHead(20, 0)
    readonly property real eaten: Stage.part(u, 0.5, 0.8)   // where what it ate is
    function girth(q) {
        var lump = (q - 0.02 - 0.8 * eaten) / 0.09
        var full = eaten > 0 && eaten < 1 ? 0.03 * Math.exp(-lump * lump) * (1 - Stage.part(eaten, 0.75, 1)) : 0
        return h * ((0.043 + 0.01 * Math.sin(Math.PI * Math.min(1, q * 1.6))) * Math.pow(1 - Stage.part(q, 0.5, 1), 0.75) + full)
    }
    readonly property var sides: spine.map(function(at, k) {
        var a = spine[Math.max(0, k - 1)], b = spine[Math.min(joints, k + 1)], span = Math.max(0.001, Math.hypot(a.x - b.x, a.y - b.y))
        return {x: at.x, y: at.y, nx: (a.y - b.y) / span, ny: -(a.x - b.x) / span, r: girth(k / joints)}
    })
    function side(k, share, more) { var p = sides[k], r = p.r * share + more; return Qt.point(p.x + p.nx * r, p.y + p.ny * r) }
    function skin(from, to, more) {     // what is between two shares of its width
        var one = [], other = []
        for (var k = 0; k < sides.length; ++k) { one.push(side(k, to, more)); other.unshift(side(k, from, -more)) }
        return one.length ? [one.concat(other, [one[0]])] : []
    }
    readonly property var bands: {      // the waves of the logo
        var all = []
        for (var k = 3; k < sides.length - 3; k += 3)
            all.push([side(k, 1, 0), side(k + 1, 1, 0), side(k + 1, 0.1, 0), side(k, -0.35, 0), side(k, 1, 0)])
        return all
    }
    Item {
        anchors.fill: parent
        visible: root.falls
        z: 1
        Shape { ShapePath { strokeWidth: -1; fillColor: root.line; fillRule: ShapePath.WindingFill; PathMultiline { paths: root.skin(-1, 1, root.h * 0.0065) } } }
        Shape { ShapePath { strokeWidth: -1; fillColor: "#0fa9ae"; fillRule: ShapePath.WindingFill; PathMultiline { paths: root.skin(-1, 1, 0) } } }
        Shape { ShapePath { strokeWidth: -1; fillColor: "#b9f8f1"; fillRule: ShapePath.WindingFill; PathMultiline { paths: root.skin(-1, -0.45, 0) } } }
        Shape { ShapePath { strokeWidth: -1; fillColor: "#22e6f5"; fillRule: ShapePath.WindingFill; PathMultiline { paths: root.bands } } }
        Art {       // the A, going down
            readonly property int k: Math.round(root.joints * (0.02 + 0.8 * root.eaten))
            readonly property var at: root.sides.length ? root.sides[k] : null
            source: root.letterArt; sourceSize: root.letterSharp
            visible: root.eaten > 0.08 && root.eaten < 0.92
            width: root.h * 0.085; height: width
            x: at ? at.x - width / 2 : 0; y: at ? at.y - height / 2 : 0
            rotation: at ? Math.atan2(at.nx, -at.ny) * 180 / Math.PI : 0
            opacity: 0.85 * Stage.part(root.eaten, 0.08, 0.16) * (1 - Stage.part(root.eaten, 0.78, 0.92))
        }
    }
    Item {
        visible: root.falls
        x: root.onHead(0, 0).x; y: root.onHead(0, 0).y
        rotation: root.aim * 180 / Math.PI
        z: 2
        Piece {
            readonly property real flick: Math.max(0, Math.sin(root.u * 60)) * (Stage.part(root.u, 0.12, 0.16) * (1 - Stage.part(root.u, 0.28, 0.31)) + Stage.part(root.u, 0.64, 0.68))
            source: root.tongueArt
            wide: 100; tall: 40; oy: 20
            unit: root.unit * 0.95
            px: root.unit * (48 + 88 * flick)
            visible: flick > 0.02
        }
        Piece { source: root.lowerArt; wide: 220; tall: 100; ox: 60; oy: 40; unit: root.unit; rotation: 42 * root.gape }
        Piece { source: root.upperArt; wide: 220; tall: 120; ox: 60; oy: 80; unit: root.unit; rotation: -48 * root.gape }
    }
}
