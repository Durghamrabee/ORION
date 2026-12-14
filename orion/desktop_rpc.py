"""Confirmed local interaction for trusted desktop front ends."""
import base64
import io
from .interaction import InteractionError

METHODS=frozenset({"desktop-launch","voice-listen","voice-speak","screen-preview","readiness"})


def desktop_dispatch(interaction,data):
    method=data["method"]
    base={"protocol","method","confirmed"}
    def result(text,**extra):
        return {"protocol":1,"ok":True,"code":"ok","text":text,**extra}
    def fail(code,text):
        return {"protocol":1,"ok":False,"code":code,"text":text}
    if method=="readiness" and set(data)=={"protocol","method"}:
        from .doctor import report
        if not interaction.core.policy.allows("system","read") or not interaction.core.system_enabled:
            return fail("permission_denied","Readiness inspection denied.")
        return result("Dependency readiness only.",readiness=report(interaction.speech_model))
    if data.get("confirmed") is not True:
        return fail("approval_required","Confirm this local action.")
    try:
        if method=="desktop-launch" and set(data)==base|{"name"}:
            return result(interaction.launch(data["name"],confirmed=True))
        if method=="voice-listen" and set(data)==base:
            return result(interaction.listen())
        if method=="voice-speak" and set(data)==base|{"text"}:
            return result(interaction.speak(data["text"]))
        if method=="screen-preview" and set(data) in (base,base|{"ocr"}):
            language=data.get("ocr")
            if language is not None and language not in ("eng","ara","eng+ara"):
                raise ValueError("Invalid OCR language")
            with interaction.capture() as image:
                summary=interaction.analyze(image)
                if language:
                    summary+="\n\nOCR:\n"+interaction.ocr(image,language)
                preview=image.convert("RGB")
                try:
                    preview.thumbnail((1280,720))
                    stream=io.BytesIO()
                    preview.save(stream,format="JPEG",quality=70)
                    payload=stream.getvalue()
                finally:
                    preview.close()
                if len(payload)>768000:
                    raise InteractionError("Preview exceeds size limit.")
                return result(summary,image=base64.b64encode(payload).decode("ascii"))
        raise ValueError("Invalid desktop request")
    except InteractionError as exc:
        return fail("interaction_error",str(exc))
    except (ValueError,TypeError):
        return fail("invalid","Invalid desktop request.")
    except Exception:
        return fail("device_error","Local device action failed. Check installed dependencies and device access.")
