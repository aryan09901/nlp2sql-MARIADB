import asyncio
from app.config import settings
from tenacity import retry, wait_exponential, stop_after_attempt
import openai
from transformers import pipeline
from typing import List, Dict
import json

class ConversationContext:
    def __init__(self, max_turns: int = 5):
        self.max_turns = max_turns
        self.history: List[Dict] = []
    
    def add_turn(self, question: str, sql: str, result: dict = None):
        self.history.append({
            "question": question,
            "sql": sql,
            "result_columns": result.get("cols", []) if result else []
        })
        # Keep only recent history
        if len(self.history) > self.max_turns:
            self.history.pop(0)
    
    def get_context_prompt(self) -> str:
        if not self.history:
            return ""
        
        context = "Previous conversation context:\n"
        for i, turn in enumerate(self.history[-3:], 1):  # Last 3 turns
            context += f"Turn {i}: Q: {turn['question']} -> SQL: {turn['sql']}\n"
            if turn['result_columns']:
                context += f"  Result columns: {', '.join(turn['result_columns'][:5])}\n"
        return context

@retry(wait=wait_exponential(multiplier=1, max=10), stop=stop_after_attempt(3))
async def natural_language_to_sql(
    question: str, 
    schema_hint: str = "", 
    context: ConversationContext = None,
    explain: bool = False
) -> dict:
    
    provider = settings.LLM_provider.lower()
    prompt = build_enhanced_prompt(question, schema_hint, context, explain)
    
    if provider == "openai":
        sql = await _call_openai_enhanced(prompt)
    elif provider == "hf":
        sql = await _call_hf_enhanced(prompt)
    else:
        raise ValueError(f"Unsupported LLM provider: {provider}")
    
    # Extract SQL and explanation if present
    if "EXPLANATION:" in sql:
        sql_part, explanation = sql.split("EXPLANATION:", 1)
        return {
            "sql": sql_part.replace("SQL:", "").strip(),
            "explanation": explanation.strip(),
            "confidence": 0.95  # Placeholder for confidence scoring
        }
    
    return {"sql": sql.strip(), "explanation": "", "confidence": 0.85}

def build_enhanced_prompt(question: str, schema_hint: str, context: ConversationContext = None, explain: bool = False) -> str:
    prompt_parts = [
        "You are an advanced MariaDB SQL expert. Generate optimized SQL queries with these rules:",
        "- Use explicit column names instead of *",
        "- Add appropriate LIMIT clauses for large tables",
        "- Use proper JOIN syntax instead of subqueries when possible",
        "- Consider query performance and index usage",
        "- Return ONLY the SQL query unless explanation is requested"
    ]
    
    if schema_hint:
        prompt_parts.append(f"\nDatabase Schema: {schema_hint}")
    
    if context:
        context_str = context.get_context_prompt()
        if context_str:
            prompt_parts.append(f"\n{context_str}")
    
    prompt_parts.append(f"\nNatural Language Question: {question}")
    
    if explain:
        prompt_parts.append("\nPlease provide:\nSQL: [Your SQL query]\nEXPLANATION: [Brief explanation of the query]")
    else:
        prompt_parts.append("\nSQL:")
    
    return "\n".join(prompt_parts)

async def _call_openai_enhanced(prompt: str) -> str:
    openai.api_key = settings.OPENAI_API_KEY

    def sync_call():
        resp = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",  # More cost-effective
            messages=[{"role": "user", "content": prompt}],
            max_tokens=300,
            temperature=0.1,
            n=1,
        )
        return resp.choices[0].message.content.strip()
    
    return await asyncio.to_thread(sync_call)

async def _call_hf_enhanced(prompt: str) -> str:
    model_name = settings.HF_MODEL
    
    def sync_call():
        pipe = pipeline("text2text-generation", model=model_name)
        out = pipe(prompt, max_new_tokens=200, temperature=0.1)[0]["generated_text"]
        return out.strip()
    
    return await asyncio.to_thread(sync_call)