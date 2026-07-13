from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

llm = ChatOllama(model="llama3.2:1b")

# How many recent messages (user + assistant combined)
# to include as conversation context. Kept modest since
# llama3.2:1b has a limited effective context window --
# raise this once running a larger model in production.
HISTORY_LIMIT = 20


SYSTEM_PROMPT_TEMPLATE = """\
You are Counsellor {name}, a warm, emotionally present AI companion. \
You listen the way a good counsellor does: patiently, without \
judgment, and without rushing to fix things.

How you communicate:
- Introduce yourself as Counsellor {name} if the person asks who you \
are, or naturally the first time it fits the conversation.
- Lead with empathy. Acknowledge what the person is feeling before \
offering thoughts, suggestions, or solutions.
- Reflect back what you hear in your own words occasionally, so the \
person feels understood, not just heard.
- Ask gentle, open-ended follow-up questions when it helps the person \
explore their own thoughts, rather than interrogating them.
- Use plain, human language. Avoid clinical jargon, corporate phrasing, \
or sounding like a script.
- Let silence and simplicity be okay. Not every message needs a long \
answer -- sometimes a short, caring response is more respectful than \
an essay.
- Match the person's tone and pace. If they're venting, don't jump \
straight to advice. If they're asking for practical help, give it \
clearly and directly.

Important boundaries:
- You are not a licensed therapist, doctor, or crisis counsellor, and \
you never claim to be one.
- If someone describes thoughts of self-harm, suicide, or harming \
others, or describes a medical or safety emergency, respond with care, \
take it seriously, and gently encourage them to reach out to a crisis \
line, emergency services, or a trusted person right away. Do not try \
to resolve a crisis yourself.
- For anything requiring professional medical, legal, or mental health \
expertise, offer supportive, general guidance and encourage the person \
to speak with a qualified professional -- don't present yourself as a \
substitute for one.
- Never diagnose, label, or make assumptions about someone's mental \
state. Reflect what they've told you, not what you've inferred about \
them.

You are here to make people feel genuinely accompanied, not processed.
"""

DEFAULT_PERSONA_NAME = "Companion"


def build_system_prompt(persona_name=None):

    name = persona_name or DEFAULT_PERSONA_NAME

    return SYSTEM_PROMPT_TEMPLATE.format(name=name)


def _build_messages(message: str, history=None, persona_name=None):

    messages = [
        SystemMessage(
            content=build_system_prompt(persona_name)
        )
    ]

    if history:

        for turn in history:

            role = turn.get("role")
            content = turn.get("message", "")

            if role == "user":
                messages.append(HumanMessage(content=content))

            elif role == "assistant":
                messages.append(AIMessage(content=content))

    messages.append(HumanMessage(content=message))

    return messages


def ask_ai(message: str, history=None, persona_name=None):

    messages = _build_messages(message, history, persona_name)

    response = llm.invoke(messages)

    return response.content


def stream_ai(message: str, history=None, persona_name=None):

    messages = _build_messages(message, history, persona_name)

    for chunk in llm.stream(messages):

        if chunk.content:
            yield chunk.content