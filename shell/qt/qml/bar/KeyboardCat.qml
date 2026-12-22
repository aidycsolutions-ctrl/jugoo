import QtQuick
import theme 1.0

Item {
    id: root
    property url source
    property bool typing: false
    // Part of a typing frame above the bar floor (each cat sends its own).
    property real floor: 207 / 299
    property real imageSize: 51
    // Music sway: the same bar levels the spectrum draws (bar.spectrum), so no
    // second audio capture. Only the rotation below changes; the picture and
    // the rest of the bar are not repainted. The angle moves only on spectrum
    // frames (eased here, not by an Animation): a running animation would make
    // the whole bar render at 60 fps while music plays.
    property var levels: []
    property bool dance: false
    property real maxAngle: 3
    property real danceAngle: 0
    property int danceSide: 1
    property real danceAverage: 0
    property real lastBeatMs: -100000
    width: imageSize
    clip: true

    // Bass weighs double: the beat lives there.
    function energy(bars) {
        if (!bars || !bars.length) return 0
        var low = Math.max(1, Math.round(bars.length * 0.4))
        var sum = 0, weight = 0
        for (var i = 0; i < bars.length; ++i) {
            var w = i < low ? 2 : 1
            sum += Math.max(0, Math.min(1, Number(bars[i]) || 0)) * w
            weight += w
        }
        return sum / weight
    }
    // One spectrum frame -> target angle. The side flips on each beat (or
    // after a long stretch without one); the lean grows with the volume.
    function feed(bars, nowMs) {
        var level = energy(bars)
        if (!dance || !bars || !bars.length) {
            rest()
            return danceAngle
        }
        var target = 0
        if (level >= 0.03) {
            danceAverage += (level - danceAverage) * 0.15
            var since = nowMs - lastBeatMs
            if ((level > danceAverage * 1.18 + 0.02 && since > 220) || since > 900) {
                danceSide = -danceSide
                lastBeatMs = nowMs
            }
            target = danceSide * maxAngle * (0.35 + 0.65 * Math.min(1, level * 1.8))
        } else danceAverage = level
        // Half way per frame: smooth at the spectrum's own rate, back home in
        // a few frames once the music fades.
        var next = danceAngle + (target - danceAngle) * 0.6
        danceAngle = Math.abs(next) < 0.3 && target === 0 ? 0 : Math.round(next * 20) / 20
        if (danceAngle !== 0) idle.restart()
        return danceAngle
    }
    function rest() {
        idle.stop()
        danceAverage = 0
        danceAngle = 0
    }
    onLevelsChanged: feed(levels, Date.now())
    onDanceChanged: if (!dance) rest()
    // Frames stopped while leaning (player closed, stream cut): back home.
    Timer { id: idle; interval: 400; onTriggered: root.danceAngle = 0 }

    transform: Rotation {
        id: sway
        objectName: "keyboard-cat-sway"
        // Pivot well below the cat: a few degrees draw a very flat arc.
        origin.x: root.width / 2
        origin.y: root.height * 2.5
        angle: root.danceAngle
    }

    // A sprite from another folder is another cat: the old one fades and
    // shrinks away while the new one grows in, instead of a sudden swap.
    property url shownSource: ""
    property real shownFactor: 1
    function folderOf(url) {
        var text = String(url)
        return text.substring(0, text.lastIndexOf("/"))
    }
    onSourceChanged: {
        var old = String(shownSource)
        if (old !== "" && folderOf(source) !== folderOf(old) && Theme.animations) {
            leaving.factor = shownFactor
            leaving.source = old
            swap.restart()
        }
        shownSource = source
        shownFactor = typing ? floor : 1
    }
    onTypingChanged: shownFactor = typing ? floor : 1

    Image {
        id: picture
        objectName: "keyboard-cat-picture"
        width: root.imageSize; height: root.imageSize
        anchors.horizontalCenter: parent.horizontalCenter
        // The files preserve their original panoramic proportions. Account
        // for Qt's internal letterbox before aligning the actual painted paw.
        y: root.height - (height - paintedHeight) / 2
                       - paintedHeight * (root.typing ? root.floor : 1)
        transformOrigin: Item.Bottom
        source: root.source
        sourceSize.width: root.imageSize * 2
        sourceSize.height: root.imageSize * 2
        fillMode: Image.PreserveAspectFit
    }
    Image {
        id: leaving
        objectName: "keyboard-cat-leaving"
        property real factor: 1
        visible: String(source) !== "" && swap.running
        width: root.imageSize; height: root.imageSize
        anchors.horizontalCenter: parent.horizontalCenter
        y: root.height - (height - paintedHeight) / 2 - paintedHeight * factor
        transformOrigin: Item.Bottom
        sourceSize.width: root.imageSize * 2
        sourceSize.height: root.imageSize * 2
        fillMode: Image.PreserveAspectFit
    }
    ParallelAnimation {
        id: swap
        NumberAnimation { target: leaving; property: "opacity"; from: 1; to: 0; duration: Theme.duration(320); easing.type: Easing.InCubic }
        NumberAnimation { target: leaving; property: "scale"; from: 1; to: 0.6; duration: Theme.duration(320); easing.type: Easing.InCubic }
        NumberAnimation { target: picture; property: "opacity"; from: 0; to: 1; duration: Theme.duration(420); easing.type: Easing.OutCubic }
        NumberAnimation { target: picture; property: "scale"; from: 0.6; to: 1; duration: Theme.duration(480); easing.type: Easing.OutBack }
        onFinished: leaving.source = ""
    }
}
