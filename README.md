# smart-invoice-analyzer

## Evaluation

Run the evaluation against the bundled LLM predictions by default:

```powershell
python eval/run_eval.py
```

Compare multiple prediction folders by passing them after `--predictions`:

```powershell
python eval/run_eval.py --predictions eval/predictions/llm eval/predictions/baseline
```

The script prints per-field metrics for each system, followed by a comparison
of overall precision, recall, and F1.