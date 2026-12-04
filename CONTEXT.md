# Stem Extractor: Context and Glossary

Shared language for the project. Terms are added as decisions are made in the design interview.
Architecture decisions live in `docs/adr/`.

## Glossary

- **Stem**: One isolated source from a mixed track (for example vocals, drums, bass, other).
- **Mix**: The full input track that stems are extracted from.
- **Separation model**: A neural network that takes a mix and outputs stems (for example SubRoformer, BS-RoFormer, Mel-RoFormer).
- **Checkpoint**: A specific set of trained weights for a separation model. Each has its own license.
- **Ensemble**: Combining the outputs of several checkpoints to improve quality.
- **Backend**: The compute target a model runs on: CUDA (cloud GPU), MPS or Core ML (Apple Silicon), or CPU.

- **Deployment**: The app running on the cloud GPU host, behind a password.
- **Local run**: The same app running on Andy's Mac for testing.
- **Job**: One request to separate one mix into stems, from upload to downloadable results.

## Scope

- Personal tool for Andy only (ADR 0001).
- Used through a simple, friendly web page (ADR 0002).
- One app: deployed to a cloud GPU for real use, run on the Mac for testing (ADR 0003).

## Open questions

Tracked in the design interview; resolved items move into ADRs.
