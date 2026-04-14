import os
from dotenv import load_dotenv
from agno.agent import Agent
from agno.db.mongo import MongoDb
from agno.tools.duckduckgo import DuckDuckGoTools

# Load environment variables
load_dotenv()

# MongoDB connection details
# Default to local MongoDB if MONGODB_URL is not set
db_url = os.getenv("MONGODB_URL", "mongodb+srv://tomgeorgethoughtminds_db_user:SjKZuZDPEYpmTkHM@cluster0.tg13fml.mongodb.net/prometheus?appName=Cluster0tomgeorge@DESKTOP-P8T")
db = MongoDb(db_url=db_url)

# Create the Agent with MongoDB storage
agent = Agent(
    name="MongoAgent",
    db=db,
    tools=[DuckDuckGoTools()],
    add_history_to_context=True,
    description="I am an agent that remembers our conversations using MongoDB.",
)

if __name__ == "__main__":
    # Example queries to demonstrate persistence
    print("--- Query 1 ---")
    agent.print_response("How many people live in Canada?")
    
    print("\n--- Query 2 ---")
    agent.print_response("What is their national anthem called?")
