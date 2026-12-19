#!/bin/bash
# copies the two backends (read-only sources) into ./src-copies and makes the few changes a local run needs
set -e
H="$(cd "$(dirname "$0")" && pwd)"; S="${REPOS:?the folder that holds the projects}"
mkdir -p "$H/apps" "$H/ohpath"
X="--exclude=.env* --exclude=.git --exclude=.venv --exclude=.DS_Store --exclude=node_modules --exclude=__pycache__"
rsync -a --delete $X --exclude=/src/ui --exclude=reports --exclude=.deepeval "$S/langgraph-ai-compliance-assistant/" "$H/apps/compliance/"
rsync -a --delete $X --exclude=/docs --exclude=terraform --exclude=/frontend/nextjs "$S/gpt-researcher/" "$H/apps/gptr/"
SP="$H/../venv/lib/python3.12/site-packages"
for p in openhood jedi parso; do ln -sfn "$SP/$p" "$H/ohpath/$p"; done
cd "$H/apps/compliance"
# 1. the LLM address becomes a setting  2. the dashboard port becomes a setting
sed -i '' 's#"https://openrouter.ai/api/v1"#os.environ["STUB_LLM"]#' src/config/init_llm.py src/infrastructure/embed/openrouter_embedder.py
sed -i '' 's#^    openhood(app)#    openhood(app, port=int(os.environ["OH_PORT"]))#' src/api/app.py
cd "$H/apps/gptr"
sed -i '' 's#"https://api.tavily.com/search"#os.environ["STUB_TAVILY"] + "/search"#' gpt_researcher/retrievers/tavily/tavily_search.py
sed -i '' 's#TavilyClient(api_key=tavily_api_key)#TavilyClient(api_key=tavily_api_key, api_base_url=os.environ["STUB_TAVILY"])#' backend/chat/chat.py
cat >> backend/server/app.py <<'P'


from openhood import openhood
openhood(app, port=int(os.environ["OH_PORT"]), **({"root": os.environ["OH_ROOT"]} if os.environ.get("OH_ROOT") else {}))
P
grep -rn "STUB_LLM" "$H/apps/compliance/src" ; grep -n "OH_PORT" "$H/apps/compliance/src/api/app.py" "$H/apps/gptr/backend/server/app.py"
