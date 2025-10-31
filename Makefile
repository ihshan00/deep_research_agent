# Makefile to scaffold Deep Research Agent project

APP_DIR=deep_research_agent/app

all: create_structure

create_structure:
	mkdir -p $(APP_DIR)
	touch $(APP_DIR)/main.py
	touch $(APP_DIR)/llm_clients.py
	touch $(APP_DIR)/logger.py
	touch $(APP_DIR)/web_tools.py
	touch $(APP_DIR)/supervisor.py
	touch deep_research_agent/streamlit_app.py
	touch deep_research_agent/requirements.txt
	touch deep_research_agent/.env.example
	touch deep_research_agent/README.md
	@echo "✅ Project structure created in deep_research_agent/"
