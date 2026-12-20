<div align="center">

# Multi-Agent Orchestrator

**A lightweight orchestration layer for LLM agents: deterministic control flow, typed shared state, validate-and-retry guards and parallel steps, demonstrated on an end-to-end quoting and inventory workflow**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![smolagents](https://img.shields.io/badge/agents-smolagents-555555)
![Pydantic](https://img.shields.io/badge/Pydantic-validation-E92063?logo=pydantic&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-ledger-003B57?logo=sqlite&logoColor=white)

</div>

A customer writes "we need 500 sheets of glossy paper and 200 cups by next Friday." Somebody has to work out which catalog items that means, check stock, reorder if needed, decide whether delivery is possible, price it, write the quote and book the sale. This project is an orchestration layer built for that kind of problem: specialized LLM agents with narrow toolsets, coordinated by a Python orchestrator that owns the control flow, the validation and the arithmetic. The models handle language, and the framework handles everything that has to be exactly right. A paper supplier's quoting and inventory workflow is the demo application.

## At a glance
| | |
|---|---|
| **Problem** | Turn messy free-text quote requests into correct quotes and sales for a paper supplier, without letting a model's mistake reach the books. |
| **Approach** | A Python orchestrator runs an inventory agent, a quote agent and an order agent in a fixed sequence. Model output is validated against Pydantic schemas and the live catalog, with retries that feed the error back. Pricing is computed in Python. |
| **Result** | 20 test requests: 8 quoted and sold, 12 declined for the right reasons (items not carried, or delivery dates that couldn't be met). Total assets ended at $50,120 from $50,000. |
| **Stack** | Python, smolagents, Pydantic, SQLite, pandas, asyncio, OpenAI models |

## How it works
```mermaid
flowchart LR
    A["Free-text request"] --> B["Quote agent<br/>parse to schema,<br/>match catalog"]
    B -->|"invalid: retry<br/>with the error"| B
    B --> C["Inventory agent<br/>check stock,<br/>restock if short"]
    C -->|"can't deliver<br/>or not carried"| X["Decline with reason"]
    C --> D{"Parallel"}
    D --> E["Quote agent<br/>price and write quote"]
    D --> F["Order agent<br/>book the sale"]
    E --> G["Customer response"]
    F --> G
```
1. **Parse.** The quote agent's model turns the request into a typed `QuoteRequest` (items, quantities, delivery date) matched against the live catalog. If the JSON doesn't validate, it's retried up to 6 times with the validation error fed back.
2. **Check stock.** The inventory agent looks up stock as of the request date and buys more from the supplier when it's short, as long as the supplier can deliver in time and there's cash to pay for it.
3. **Decline early.** Requests for items the company doesn't carry, or that can't arrive by the delivery date, get a clear explanation instead of a quote.
4. **Quote and sell in parallel.** Writing the quote and booking the sale don't depend on each other, so they run concurrently with `asyncio.gather`.
5. **Price in code.** The model only picks a discount style (from a fixed list, informed by similar past quotes) and labels the customer's mood. Python computes the totals, and the model writes the explanation around them.

## Design decisions
- **A workflow, not an autonomous agent.** In the terms of Anthropic's [Building effective agents](https://www.anthropic.com/research/building-effective-agents), the orchestrator owns the control flow and the agents own narrow tasks. A bad model answer can't skip the stock or delivery checks, because code decides what runs next.
- **Narrow tools per agent.** Each agent only gets the tools for its job, which keeps tool choice simple and failures easy to trace.
- **Typed shared state.** One Pydantic `SessionState` carries the request between agents, so nothing is lost or reinterpreted in hand-offs.
- **Validate, then retry with feedback.** Every model output that drives an action is checked against a schema or a fixed label list first.
- **Arithmetic stays out of the model.** Prices, discounts and totals are computed in Python, so a quote can't contain an invented number.

## Results
| Outcome | Requests |
|---|---:|
| Quoted and sold | 8 |
| Declined: items not carried | 6 |
| Declined: delivery date can't be met | 6 |

| | Start | End |
|---|---:|---:|
| Cash | $45,059.70 | $45,856.10 |
| Inventory value | $4,940.30 | $4,263.90 |
| Total assets | $50,000.00 | $50,120.00 |

Every decline came with a specific reason, for example an item that only appeared in old quotes, or a large order that couldn't arrive before the requested date. My design write-up also found the main business weakness: the system sells at cost, and discounts can push a price below cost, so it doesn't make money on these sales. The full run log is in `project/output.txt`.

## What I'd do next
- Add a margin floor so no quote goes below cost.
- Evaluate on a larger, labeled set of requests and report parse accuracy and decline correctness.
- Log every model call and its validation result, to measure how often retries are needed.

## Files
| File | What it is |
|---|---|
| `project/orchestrator.py` | The agents, tools, orchestrator and test run |
| `project/output.txt`, `project/test_results.csv` | The run log and per-request results |
| `design-writeup.docx` | Design write-up and evaluation |
| `architecture.pdf` | Agent diagram |

Originally a Udacity course project (Agentic AI Nanodegree, April 2026); Udacity provided the base code and data. I wrote this README in collaboration with Claude.

---
<sub>Built by <b>Shane Lester</b>. <a href="https://www.linkedin.com/in/shane-l">LinkedIn</a> · <a href="https://github.com/Shane-Lester100">GitHub</a></sub>
