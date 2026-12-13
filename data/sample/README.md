# Synthetic sample data

This folder is populated automatically by `run_pipeline.py --source sample` using `src/generate_sample_data.py`.

The deterministic sample data is synthetic and exists only to exercise the pipeline and dashboard. It does not represent actual orders, customers, sellers or company performance.

Regenerate 4,500 sample orders with:

```bash
python src/generate_sample_data.py --orders 4500 --seed 42
```

The generated schema is intentionally close to the Olist e-commerce tables so the same pipeline can process the optional historical dataset.
