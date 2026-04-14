import os
from typing import List
from pydantic import BaseModel
from dotenv import load_dotenv

from agno.agent import Agent
from agno.team import Team
from agno.db.mongo import MongoDb
from agno.models.openai import OpenAIChat
from agno.tools.hackernews import HackerNewsTools
from agno.tools.websearch import WebSearchTools

# Load environment variables
load_dotenv()

# MongoDB setup
db_url = os.getenv("MONGODB_URL", "mongodb+srv://tomgeorgethoughtminds_db_user:SjKZuZDPEYpmTkHM@cluster0.tg13fml.mongodb.net/prometheus?appName=Cluster0tomgeorge@DESKTOP-P8T")
db = MongoDb(db_url=db_url)

# Output schema for the team
class Article(BaseModel):
    title: str
    summary: str
    key_points: List[str]
    reference_links: List[str]

# 1. HackerNews Researcher Agent
hn_researcher = Agent(
    name="HN Researcher",
    role="Gets top stories from Hacker News",
    tools=[HackerNewsTools()],
    description="I specialize in finding interesting stories on Hacker News.",
)

# 2. Web Searcher Agent
web_searcher = Agent(
    name="Web Searcher",
    role="Searches the web for additional context",
    tools=[WebSearchTools()],
    description="I find more information and context about topics across the internet.",
)

# 3. Reporter Agent
reporter = Agent(
    name="Reporter",
    role="Synthesizes information into a final report",
    description="I am a professional journalist who crafts engaging and accurate reports.",
)

# Multi-Agent Team with MongoDB storage
hn_team = Team(
    name="HackerNews Newsroom",
    model=OpenAIChat(id=os.getenv("OPEN_AI_MODEL", "gpt-4o-mini")),
    members=[hn_researcher, web_searcher, reporter],
    db=db,
    instructions=[
        "First, search Hacker News for the top stories based on the user's request.",
        "Then, for each interesting story, ask the Web Searcher to find more background information.",
        "Finally, have the Reporter synthesize all information into a structured article.",
    ],
    output_schema=Article,
    markdown=True,
    show_members_responses=True,
    add_history_to_context=True,
)

if __name__ == "__main__":
    # Run the team
    hn_team.print_response("Write a detailed article about the top 2 trending stories on Hacker News today.")
