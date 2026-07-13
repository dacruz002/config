from django.urls import path
from .views import (
    chat,
    chat_page,
    conversations,
    end_session,
    session_status,
    new_chat,
    stream_message,
    speak_text,
    rename_conversation,
    delete_conversation,
    toggle_pin_conversation,
    bulk_delete_conversations,
)

urlpatterns = [
    path("chat/", chat_page, name="chat_page"),
    path("send/", chat, name="chat"),
    path("end-session/", end_session, name="end_session"),
    path("session-status/", session_status, name="session_status"),
    path("chat/<int:session_id>/", chat_page, name="chat_session"),
    path("conversations/", conversations, name="conversations"),
    path("new/", new_chat, name="new_chat"),
    path("stream/", stream_message, name="stream_message"),
    path("speak/", speak_text, name="speak_text"),
    path("rename/<int:session_id>/", rename_conversation, name="rename_conversation"),
    path("delete/<int:session_id>/", delete_conversation, name="delete_conversation"),
    path("toggle-pin/<int:session_id>/", toggle_pin_conversation, name="toggle_pin_conversation"),
    path("bulk-delete/", bulk_delete_conversations, name="bulk_delete_conversations"),
]