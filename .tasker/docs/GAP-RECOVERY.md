# Review a caption gap

An interval longer than 30 seconds between captions adds a `review_gaps_seconds` column to Collection report.csv. For transcript panel captions, Tasker compares start times because the panel infers durations. A gap can be silence. Short omissions can go undetected.

From the extracted project folder, use `python -B .tasker/scripts/tasker.py verify --run-id RUN_ID`. Find the video ID and exact start and end seconds under `caption_gaps`. Listen to the source first.

## Optional English audio recovery

Use only material you have permission to transcribe. Normal collection needs no speech model. Recovery requires Chrome, access to the video and separate local packages and model files. The ZIP includes neither the model nor these packages.

1. Choose `.tasker/.runtime/gap-linux` on Linux or `.tasker/.runtime/gap-win32` on Windows. Substitute that path for RUNTIME below. Use Python 3.13 or a compatible interpreter with pip.
2. Run `python -m pip install --target RUNTIME/packages faster-whisper==1.2.1 playwright==1.66.1 numpy`.
3. Put config.json, model.bin, tokenizer.json and vocabulary.txt from [small.en](https://huggingface.co/Systran/faster-whisper-small.en/tree/d1d751a5f8271d482d14ca55d9e2deeebbae577f) in `RUNTIME/model`.
4. Replace the placeholders with the verified values and choose a new file outside the project.

```sh
python -B .tasker/scripts/recover_gap.py --run-id RUN_ID --video VIDEO_ID --gap START END --output "../recovered.txt"
```

Chrome plays the interval with up to three seconds of surrounding audio. Recognition runs locally. Only words with estimated midpoints inside the gap appear in the separate RECOVERED TEXT file. Check both joins and any pauses against playback before quoting. Even a clean coverage report cannot prove completeness. Original captions and exports stay unchanged.
