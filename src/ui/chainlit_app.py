import chainlit as cl

@cl.on_chat_start
async def start():
    """Called when a new chat session starts."""
    welcome_message = """👋 Hello! I'm **Erica**, your AI assistant. How can I help you today?

**Quick Access:**
📊 [**View Knowledge Graph**](http://localhost:8000/public/visualize.html) - Click to explore the interactive knowledge graph

**Tips:**
- Ask me questions (coming soon!)
- The graph shows relationships between concepts, technologies, and more
- Click and drag to pan, scroll to zoom in the graph
"""
    
    await cl.Message(content=welcome_message).send()
    
    # Store session information if needed
    cl.user_session.set("session_id", cl.user_session.get("id"))


@cl.on_message
async def main(message: cl.Message):
    """
    Handle incoming messages from the user.
    For now, this is a simple echo bot. Later we'll connect it to the query system.
    """
    user_message = message.content.strip()
    
    # Send a thinking message
    msg = cl.Message(content="")
    await msg.send()
    
    # Simulate processing (replace this with actual query system later)
    response = f"You said: '{user_message}'\n\n"
    response += "I'm currently in demo mode. Soon I'll be connected to the knowledge graph "
    response += "to provide you with intelligent responses based on the ingested data!\n\n"
    response += "📊 [**View Knowledge Graph**](http://localhost:8000/public/visualize.html)"
    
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
