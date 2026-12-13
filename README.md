# Smart Museum Assistant

[Presentation](docs/museum_assistant_presentation.pdf) · [Demo video](https://drive.google.com/file/d/1NTK9N3I18OX0bZg8GqYdgygyKwkH08eq/view?usp=sharing) · [Project report](docs/museum_assistant_report.pdf) · [Project banner](docs/museum_assistant_banner.pdf)

A mobile guide for the Grand Egyptian Museum. Scan an exhibit’s QR code, ask a question in English, or get directions from the scanned location. Before the assistant acts on a voice request, you can check what it heard and clarify the exhibit you meant.

![Eight screens from the team presentation show the map, QR scanner, exhibit details, recording, processing, transcript review, answer and directions.](docs/visitor_interface.png)

## How it works

- **Exhibit questions.** The assistant looks up the exhibit and checks the answer against its museum document. If the document lacks the requested detail, it tells the visitor.
- **Indoor directions.** A QR scan sets the starting point. PostgreSQL stores 1,271 routes for a map with 80 nodes and 85 edges. Asking about another exhibit preserves the visitor’s location.
- **Speech recognition.** Multilingual Whisper Small transcribes the question. With the research bundle installed, WavLM can also show an accent prediction. Automatic switching to accent-specific adapters is disabled.

## Results

The team evaluated museum-name recovery and query handling on 168 saved speech transcripts. The same transcripts were used for both measurements.

| Measure | Before | After |
|---|---:|---:|
| Correct exhibit or destination, across 156 requests that required one | 55.13% | 91.03% |
| Correct intent and required entity, across all 168 requests | 57.14% | 91.67% |

The second measure is a task-success proxy. The evaluator used the expected request type to narrow the list of possible exhibits or destinations. [Query results](results/museum_query_regression.json) · [Separate speech recognition comparison](results/human_speech_policy_comparison.csv)

In a separate study with the accent known in advance, selecting the matching Whisper Small English adapter reduced word error rate by **26.61% for Arabic-accented English** and **36.07% for Chinese-accented English** relative to the base model. Each comparison used 150 clean held-out clips. Automatic selection improved word error rate by only 2.56% on the clean human recordings, so the app uses the general model.

## Run locally

The frontend uses React and Vite. The FastAPI backend uses PostgreSQL for exhibits and routes, FFmpeg and Whisper for audio, and Groq for exhibit answers. The museum catalogue, descriptions, photos and floor plan are local inputs. Start with the [Windows setup guide](docs/local_setup.md) for data, models, and configuration.

Once configured, run these commands from the project root in separate PowerShell windows.

```powershell
.\scripts\start_backend.ps1
```

```powershell
.\scripts\start_frontend.ps1
```

Open the visitor app at http://localhost:5173.

## Team

Bassant Khaled, Nour Hesham, Yara Yasser and Youssef Gamal. Supervised by Dr. Ayman El-Kilany, Data Science Department, Faculty of Computers and Artificial Intelligence, Cairo University. [Model and dataset notices](docs/third_party_notices.md)
