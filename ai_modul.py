import io
import json

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, Message
from anthropic import AsyncAnthropic
from docx import Document
from pptx import Presentation

ai_router = Router()
client = AsyncAnthropic()
MODEL = "claude-sonnet-5-6"
busy = set()

SYSTEM = (
    "Sen studentlerge járdemshiseń. Tek Qaraqalpaq tilinde, latın álipbesinde jaz. "
    "Ózbek yamasa qazaq sózlerin aralastırma. Oylap tabılǵan derek, citata "
    "hám statistika jazba. Markdown belgilerin qollanba."
)


async def ask(prompt, max_tokens=4000):
    r = await client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(b.text for b in r.content if b.type == "text").strip()


def to_bytes(obj):
    buf = io.BytesIO()
    obj.save(buf)
    return buf.getvalue()


def make_docx(title, sections):
    doc = Document()
    doc.add_heading(title, 0)
    for head, body in sections:
        doc.add_heading(head, 1)
        for par in body.split("\n"):
            if par.strip():
                doc.add_paragraph(par.strip())
    return to_bytes(doc)


async def slayd(tema):
    raw = await ask(
        f"'{tema}' temasında 10 slaydlıq prezentaciya dúz. Tek JSON qaytar: "
        '[{"title": "...", "points": ["...", "..."]}]. '
        "Hár slaydta 3-5 qısqa punkt."
    )
    data = json.loads(raw[raw.find("["): raw.rfind("]") + 1])
    prs = Presentation()
    first = prs.slides.add_slide(prs.slide_layouts[0])
    first.shapes.title.text = tema
    for s in data:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = s["title"]
        slide.placeholders[1].text = "\n".join(s["points"])
    return "slayd.pptx", to_bytes(prs)


async def referat(tema):
    sections = []
    for p in ["Kirisiw", "Tiykarǵı bólim", "Juwmaqlaw"]:
        text = await ask(
            f"'{tema}' temasındaǵı referattıń '{p}' bólimin jaz. "
            "Bólim atın qayta jazba."
        )
        sections.append((p, text))
    return "referat.docx", make_docx(tema, sections)


async def kurs(tema):
    reja = await ask(f"'{tema}' temasındaǵı kurs jumısınıń rejesin dúz.", 1500)
    parts = [
        "Kirisiw",
        "I bap. Teoriyalıq tiykarlar",
        "II bap. Analiz",
        "III bap. Usınıslar",
        "Juwmaqlaw",
    ]
    sections = [("Reje", reja)]
    for p in parts:
        text = await ask(
            f"Kurs jumısı teması: '{tema}'.\nReje:\n{reja}\n\n"
            f"Tek '{p}' bólimin tolıq hám ilimiy stilde jaz.",
            6000,
        )
        sections.append((p, text))
    return "kurs_jumisi.docx", make_docx(tema, sections)


async def handle(message, command, maker):
    tema = (command.args or "").strip()[:200]
    if not tema:
        await message.answer(f"Temanı jazıń. Mısalı: /{command.command} Aral teńizi")
        return
    uid = message.from_user.id
    if uid in busy:
        await message.answer("Aldıńǵı tapsırmańız ele tayarlanbaqta.")
        return
    busy.add(uid)
    try:
        await message.answer("Tayarlanbaqta, bir neshe minut kútiń...")
        name, data = await maker(tema)
        await message.answer_document(
            BufferedInputFile(data, filename=name),
            caption="Tayar. Tekstti hám faktlerdi tekserip shıǵıń.",
        )
    except Exception as e:
        print("AI qátesi:", e)
        await message.answer("Qátelik boldı. Keyinirek qayta urınıp kóriń.")
    finally:
        busy.discard(uid)


@ai_router.message(Command("slayd"))
async def cmd_slayd(message: Message, command: CommandObject):
    await handle(message, command, slayd)


@ai_router.message(Command("referat"))
async def cmd_referat(message: Message, command: CommandObject):
    await handle(message, command, referat)


@ai_router.message(Command("kurs"))
async def cmd_kurs(message: Message, command: CommandObject):
    await handle(message, command, kurs)
