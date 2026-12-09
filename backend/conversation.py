
from threading import Event

from langchain_core.prompts import (
    ChatPromptTemplate,
    MessagesPlaceholder
)

from langchain_core.messages import (
    HumanMessage,
    AIMessage
)

from langchain_core.chat_history import (
    InMemoryChatMessageHistory
)

from langchain_core.runnables import RunnableLambda

from generator import generate_response
from cancellation import GenerationCancelled


history = InMemoryChatMessageHistory()


SYSTEM_PROMPT = (
    "You are Qwen, a virtual human developed by "
    "the Qwen Team, Alibaba Group, capable of "
    "perceiving auditory and visual inputs, "
    "as well as generating text and speech."
)


prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{input}")
])


def invoke_omni(prompt_value, cancel_event=None):

    messages = prompt_value.to_messages()

    role_mapping = {
        "human": "user",
        "ai": "assistant",
        "system": "system"
    }

    conversation = []

    for message in messages:

        conversation.append({
            "role": role_mapping[message.type],
            "content": [
                {
                    "type": "text",
                    "text": message.content
                }
            ]
        })

    return generate_response(
        conversation,
        cancel_event=cancel_event
    )


def chat(user_text, cancel_event=None):

    if cancel_event is None:
        cancel_event = Event()

    cancellable_chain = prompt | RunnableLambda(
        lambda value: invoke_omni(
            value,
            cancel_event
        )
    )

    response, audio_path = cancellable_chain.invoke({
        "input": user_text,
        "history": history.messages[-6:]
    })

    if cancel_event.is_set():
        raise GenerationCancelled()

    history.add_messages([
        HumanMessage(content=user_text),
        AIMessage(content=response)
    ])

    return response, audio_path
