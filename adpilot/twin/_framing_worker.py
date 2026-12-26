"""Isolated local framing or bounded Basic lip tracking. No account data or provider keys."""
import ctypes
import errno
import io
import json
from pathlib import Path
import resource
import sys


RUNTIME = Path(__file__).resolve().parents[2] / ".venv" / "framing"


def isolate():
    """Install the network filter before loading the SDK or decoding input.
    Inference is optional on hosts without this Linux isolation primitive.
    """
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_load.argtypes = lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7fff0000)  # SCMP_ACT_ALLOW
    if not ctx:
        raise RuntimeError("Cannot initialize the inference filter")
    try:
        for name in (b"socket", b"connect", b"sendto", b"sendmsg", b"io_uring_setup"):
            nr = lib.seccomp_syscall_resolve_name(name)
            if nr < 0 or lib.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, nr, 0):
                raise RuntimeError("Cannot configure the inference filter")
        if lib.seccomp_load(ctx):
            raise RuntimeError("Cannot install the inference filter")
    finally:
        lib.seccomp_release(ctx)


def decode(payload):
    from PIL import Image, ImageOps

    with Image.open(io.BytesIO(payload), formats=["PNG", "JPEG", "WEBP"]) as src:
        if (min(src.size) < 96 or src.width * src.height > 16_000_000 or
                max(src.size) > 10 * min(src.size) or getattr(src, "is_animated", False)):
            raise ValueError("Unsupported still")
        src.draft("RGB", (640, 640))
        src.thumbnail((640, 640), Image.Resampling.LANCZOS)
        frame = ImageOps.exif_transpose(src)
        if "A" in frame.getbands() or "transparency" in frame.info:
            rgba = frame.convert("RGBA")
            frame = Image.new("RGB", rgba.size, "#888888")
            frame.paste(rgba, mask=rgba.getchannel("A"))
        return frame.convert("RGB")


def empty():
    return dict(mode="default", face=None, visible_hands=None, props=[], confidence=0.)


def measure(frame):
    import mediapipe as mp
    import numpy as np

    vision = mp.tasks.vision
    w, h = frame.size

    def options(model):
        return mp.tasks.BaseOptions(model_asset_path=str(RUNTIME / model))

    def image(pixels):
        return mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(pixels))

    def boxes(items):
        for d in items.detections:
            b = d.bounding_box
            yield (d.categories[0].category_name, float(d.categories[0].score),
                   max(0., b.origin_x / w), max(0., b.origin_y / h),
                   min(1., (b.origin_x+b.width) / w), min(1., (b.origin_y+b.height) / h))

    full = image(frame)
    with vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
        base_options=options("blaze_face_short_range.tflite"), min_detection_confidence=.4
    )) as detector:
        faces = sorted(boxes(detector.detect(full)), key=lambda a: a[5]-a[3], reverse=True)
    with vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=options("pose_landmarker_lite.task"), num_poses=2,
        min_pose_detection_confidence=.45
    )) as pose:
        people = pose.detect(full).pose_landmarks

    def seen(lm):
        return 0 <= lm.x < 1 and 0 <= lm.y < 1 and min(lm.visibility, lm.presence) >= .55

    heads = [p for p in people if all(seen(p[i]) for i in (0, 2, 5))]
    people = [p for p in heads if seen(p[11]) and seen(p[12])]
    people.sort(key=lambda p: abs(p[11].x-p[12].x), reverse=True)
    if len(people) > 1 and abs(people[1][11].x-people[1][12].x) > .55 * abs(people[0][11].x-people[0][12].x):
        return empty()
    if not people:
        if len(faces) == 1 and faces[0][1] > .8 and faces[0][5]-faces[0][3] >= .29:
            # A tight landscape crop can end above the shoulders. Distinguish
            # wrists projected outside the image from an unavailable pose.
            outside = (len(heads) == 1 and all(heads[0][i].y >= 1 for i in (11, 12, 15, 16))
                       and all(heads[0][i].presence < .2 for i in (15, 16)))
            return dict(mode="close", face=faces[0][2:], visible_hands=0 if outside else None,
                        props=[], confidence=.76)
        return empty()
    p = people[0]
    nose = p[0]
    # At full-body scale a lapel or a hand can look like a second face.
    # Require one complete pose, then recheck conflicting boxes at higher
    # magnification. Keep any strong or independently confirmed second face.
    def contains_nose(box):
        return box[2] < nose.x < box[4] and box[3] < nose.y < box[5]

    if (len(heads) == 1 and 0 < len(faces) <= 3 and not all(map(contains_nose, faces))
            and all(seen(p[i]) for i in (23, 24, 25, 26, 27, 28))):
        with vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
            base_options=options("blaze_face_short_range.tflite"), min_detection_confidence=.4
        )) as detector:
            def confirm(box):
                _, probability, x1, y1, x2, y2 = box
                if contains_nose(box) or probability >= .8:
                    return True
                u, v = round((x1+x2)*w/2), round((y1+y2)*h/2)
                radius = max(1, round(max((x2-x1)*w, (y2-y1)*h)))
                detail = frame.crop((u-radius, v-radius, u+radius, v+radius))
                for detection in detector.detect(image(detail)).detections:
                    area = detection.bounding_box
                    if (area.origin_x <= radius < area.origin_x + area.width and
                            area.origin_y <= radius < area.origin_y + area.height):
                        return True
                return False

            faces = [box for box in faces if confirm(box)]
    if len(faces) > 1 and faces[1][5]-faces[1][3] > .55 * (faces[0][5]-faces[0][3]):
        return empty()
    if faces:
        _, score, x, y, r, b = faces[0]
        if not (x < nose.x < r and y < nose.y < b):
            return empty()
    else:
        # A distant face can be smaller than the short-range detector supports.
        if not all(seen(p[i]) for i in (7, 8, 9, 10, 25, 26, 27, 28)):
            return empty()
        half = abs(p[7].x - p[8].x) * .68
        if not .015 < half < .20:
            return empty()
        x, r = max(0., nose.x-half), min(1., nose.x+half)
        y, b = max(0., nose.y-1.6*half*w/h), min(1., nose.y+half*w/h)
        score = .7
    def hand(i):
        wrist = p[i]
        # A cropped hand can lose fingers. Require both the corresponding
        # elbow and a visible digit before accepting a marginal wrist.
        return seen(wrist) or (0 <= wrist.x < 1 and 0 <= wrist.y < 1
                               and wrist.visibility >= .50 and wrist.presence >= .75
                               and seen(p[i-2]) and any(seen(p[i+j]) for j in (2, 4, 6)))

    hands = sum(hand(i) for i in (15, 16))
    result = dict(mode="default", face=(x, y, r, b), visible_hands=hands, props=[], confidence=0.)
    if all(seen(p[i]) for i in (23, 24, 25, 26, 27, 28)) and min(p[27].y, p[28].y) > b+.35:
        return dict(result, mode="wide", confidence=.9)
    with vision.ObjectDetector.create_from_options(vision.ObjectDetectorOptions(
        base_options=options("efficientdet_lite0.tflite"), score_threshold=.18, max_results=22
    )) as detector:
        objects = list(boxes(detector.detect(full)))
        # Hands and tableware can be small in a portrait framing. Also check
        # the lower half, ignoring category scores from the background above.
        near = {}
        flat_device = False
        if hands:
            table = image(frame.crop((0, h//2, w, h)))
            for d in detector.detect(table).detections:
                c = d.categories[0]
                box = d.bounding_box
                if (c.category_name == "cell phone" and c.score >= .45
                        and box.width >= w*.18 and box.width >= 1.6*box.height):
                    flat_device = True
                near[c.category_name] = max(near.get(c.category_name, 0.), c.score)
    large = [o for o in objects if o[0] == "person" and o[1] > .5 and o[5]-o[3] > .48]
    if len(large) > 1:
        return empty()
    # Classify small regions around the lower face and shoulders for boom mics.
    # A COCO detector alone cannot distinguish a mic from a desk lamp.
    mic = 0.
    drink = 0.
    device = 0.
    with vision.ImageClassifier.create_from_options(vision.ImageClassifierOptions(
        base_options=options("efficientnet_lite0.tflite"), max_results=8
    )) as classifier:
        center = max(.32, min(.68, nose.x))
        top = max(0., min(.48, nose.y-.08))
        crops = [(0., 0., 1., 1.), (0., .20, .48, .60), (.52, .20, 1., .60), (0., top, center, top+.40), (center, top, 1., top+.40),
                 (0., top+.12, center+.10, top+.56), (center-.10, top+.12, 1., top+.56)]
        if hands:
            crops += [(0., .52, .62, 1.), (.38, .52, 1., 1.), (0., .68, 1., 1.)]
        for left, upper, right, lower in crops:
            crop = frame.crop((round(w*left), round(h*upper), round(w*right), min(h, round(h*lower))))
            for c in classifier.classify(image(crop)).classifications[0].categories:
                if c.category_name == "microphone":
                    mic = max(mic, c.score)
                if upper > .45 and c.category_name in ("espresso", "coffee mug", "cup"):
                    drink = max(drink, c.score)
                if upper > .28 and c.category_name in ("notebook", "laptop", "hand-held computer"):
                    device = max(device, c.score)
    props = set()
    if flat_device and min(p[15].y, p[16].y) > .5:
        props.add("tablet")
    for name, strength, l, t, right, bottom in objects:
        if bottom < max(b, .46):
            continue
        if name == "cup" and strength >= .32 and (drink >= .08 or min(l,1-right) > .03):
            props.add("cup")
        if name == "dining table" and strength >= .32 and bottom > .65:
            props.add("desk")
        if name == "laptop" and strength >= .54:
            props.add("laptop")
        if (name == "cell phone" and strength >= .22 and right-l > .17 and
                (right-l)*w > (bottom-t)*h*1.6 and device >= .20):
            props.add("tablet")
    if drink >= .4 or near.get("cup", 0.) >= .60:
        props.add("cup")
    # Resting forearms and horizontal wrists give evidence of a work
    # surface without requiring the classifier to name a particular device.
    supported = hands and all(seen(p[j]) for j in (13, 14, 15, 16)) and (
        min(p[15].y, p[16].y) > .52 and abs(p[15].y-p[16].y) < .16
        and abs(p[15].x-p[13].x)+abs(p[16].x-p[14].x) > .17)
    if mic >= .10:
        props.add("microphone")
        mode = "podcast"
    elif hands == 0 and b-y >= .16 and score >= .62:
        props.clear()  # No reachable surface in this tight crop.
        mode = "close"
    elif "cup" in props and hands:
        mode = "cafe"
    elif hands and (supported or props.intersection({"desk", "laptop", "tablet"}) or
                    (max(device, near.get("laptop", 0.)) >= .35 and min(p[15].y, p[16].y) > .55)):
        mode = "desk"
        props.add("desk")
    else:
        mode = "default"
    return dict(result, mode=mode, props=sorted(props),
                confidence=min(.94, (score+.8)/2) if mode != "default" else 0.)


def lip_points(w, h, count):
    """Same-take Basic only. Return four transient points or abstain for a frame."""
    import mediapipe as mp
    import numpy as np

    size = w*h*count
    if not (160 <= min(w,h) <= max(w,h) <= 960 and 1 <= count <= 64 and size <= 16_000_000):
        raise ValueError("Invalid batch")
    packed = sys.stdin.buffer.read(size+1)
    if len(packed) != size:
        raise ValueError("Bad length")
    vision = mp.tasks.vision
    base = mp.tasks.BaseOptions(model_asset_path=str(RUNTIME / "blaze_face_short_range.tflite"))
    options = vision.FaceDetectorOptions(base_options=base, min_detection_confidence=.45)
    result = []
    with vision.FaceDetector.create_from_options(options) as detector:
        def find(a):
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(a))
            return detector.detect(image).detections

        for plane in np.frombuffer(packed, np.uint8).reshape(count, h, w):
            result.append(None)
            rgb = np.repeat(plane[:, :, None], 3, axis=2)
            view = rgb
            wide = find(view)
            if not wide and h > w:
                # A distant face can be missed at full portrait scale. Check
                # the full-width upper square as a second independent view.
                view = rgb[:w]
                wide = find(view)
            if len(wide) != 1:
                continue
            x, y, r = w//2, round(.27*h), round(.38*w)
            x0, y0 = max(0,x-r), max(0,y-r)
            roi = rgb[y0:y+r, x0:x+r]
            faces = find(roi)
            if len(faces) != 1 or faces[0].categories[0].score < .80:
                continue
            pts = np.array([[x0+p.x*roi.shape[1], y0+p.y*roi.shape[0]]
                            for p in faces[0].keypoints[:4]])
            mouth = wide[0].keypoints[3]
            if np.linalg.norm(pts[3] - [mouth.x*w, mouth.y*len(view)]) <= .6*np.linalg.norm(pts[1]-pts[0]):
                result[-1] = pts.tolist()
    return result


if __name__ == "__main__":
    isolate()
    sys.path.insert(0, str(RUNTIME))
    if len(sys.argv) == 5 and sys.argv[1] == "--lip-points":
        print(json.dumps(lip_points(*map(int, sys.argv[2:])), allow_nan=False))
        sys.exit(0)
    if sys.argv[1:] == ["--check"]:
        import socket
        from PIL import Image
        try:
            socket.socket()
        except PermissionError:
            pass
        else:
            raise RuntimeError("Expected network isolation")
        if measure(Image.new("RGB", (192, 256))) != empty():
            raise RuntimeError("Expected neutral output for a blank image")
        # A blank frame skips object recognition in normal operation.
        import mediapipe as mp
        for model, task in (("efficientdet_lite0", mp.tasks.vision.ObjectDetector),
                            ("efficientnet_lite0", mp.tasks.vision.ImageClassifier)):
            with task.create_from_model_path(str(RUNTIME / (model + ".tflite"))):
                pass
        print("Local CPU models loaded and network isolation verified")
        sys.exit(0)
    try:
        still = decode(sys.stdin.buffer.read(16_000_001))
    except (ValueError, SyntaxError, EOFError, OSError):
        print(json.dumps(empty()))
    else:
        print(json.dumps(measure(still), allow_nan=False))
