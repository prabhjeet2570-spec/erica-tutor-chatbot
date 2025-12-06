"""
Chainlit Chatbot UI for Erica
This provides an interactive chat interface to communicate with Erica.
"""

import chainlit as cl


@cl.on_chat_start
async def start():
    """Called when a new chat session starts."""
    await cl.Message(
        content="👋 Hello! I'm **Erica**, your AI assistant. How can I help you today?",
    ).send()
    
    # Store session information if needed
    cl.user_session.set("session_id", cl.user_session.get("id"))


@cl.on_message
async def main(message: cl.Message):
    """
    Handle incoming messages from the user.
    For now, this is a simple echo bot. Later we'll connect it to the query system.
    """
    user_message = message.content
    
    # Send a thinking message
    msg = cl.Message(content="")
    await msg.send()
    
    # Simulate processing (replace this with actual query system later)
    response = f"You said: '{user_message}'\n\n"
    response += "I'm currently in demo mode. Soon I'll be connected to the knowledge graph "
    response += "to provide you with intelligent responses based on the ingested data!"
    
    # Update the message with the response
    msg.content = response
    await msg.update()


@cl.on_chat_end
async def end():
    """Called when a chat session ends."""
    print("Chat session ended")


@cl.on_chat_resume
async def resume(thread: dict):
    """Called when a chat session is resumed."""
    await cl.Message(
        content="Welcome back! Our conversation has been resumed.",
    ).send()
