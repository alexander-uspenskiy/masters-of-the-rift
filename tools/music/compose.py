"""Generates the game's music with ACE-Step 1.5 (MIT licence), run from a checkout of that project:

  cd ../ACE-Step-1.5 && ACESTEP_LM_BACKEND=mlx uv run python ../MoR/tools/music/compose.py <out dir> [takes] [piece ...]

Writes <out>/<piece>_<take>.wav. All pieces stay around D so that they can follow one another in the trailer.
"""
import os, sys, time

HALL = ("late romantic and modernist symphony orchestra, 1960s space film grandeur, very wide stereo concert hall, long natural reverb, "
        "huge deep low end, enormous dynamic range, acoustic orchestral recording, high fidelity, instrumental")
PIECES = {
    "explore": dict(bpm=66, key="C Major", seconds=120, caption=(
        "Monumental sunrise-in-space orchestral tone poem, starts on a very low sustained pipe organ pedal and contrabassoon drone, "
        "then slow solemn unison trumpets rise in wide open intervals, blazing full orchestra chords, pounding solo timpani strokes, "
        "massive brass and full pipe organ climax, majestic, triumphant, awe of the cosmos, " + HALL)),
    "contact": dict(bpm=60, key="C Minor", seconds=100, caption=(
        "Eerie avant-garde orchestral sound mass for an encounter with an unknown alien intelligence, dense slowly shifting clusters of "
        "wordless choir voices and high strings, micropolyphony, no melody, no beat, deep organ and contrabass drone beneath, "
        "swelling and receding, uneasy, mysterious, cosmic dread, " + HALL)),
    "battle": dict(bpm=132, key="C Minor", seconds=110, caption=(
        "Ferocious symphonic battle music in space, pounding timpani and orchestral bass drums, massive horns, trombones and tuba in "
        "blazing fanfares, driving low strings in cellos and basses, pipe organ pedal thunder, colossal, relentless, heroic, " + HALL)),
}


def main():
    out, takes = os.path.abspath(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 3
    names = sys.argv[3:] or list(PIECES)
    os.makedirs(out, exist_ok=True)
    root = os.getcwd()
    sys.path.insert(0, root)
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler
    dit, lm = AceStepHandler(), LLMHandler()
    print(dit.initialize_service(project_root=root, config_path="acestep-v15-turbo", device="auto"))
    print(lm.initialize(checkpoint_dir=os.path.join(root, "checkpoints"), lm_model_path="acestep-5Hz-lm-1.7B", backend="mlx", device="auto"))
    for n in names:
        p = PIECES[n]
        for k in range(takes):
            if os.path.exists(f"{out}/{n}_{k}.wav"):
                continue                                      # macOS can stop a long GPU job; run again to go on
            t, seed = time.time(), 1000 + k * 77
            r = generate_music(dit, lm, GenerationParams(
                caption=p["caption"], lyrics="[Instrumental]", instrumental=True, bpm=p["bpm"], keyscale=p["key"],
                timesignature="4", duration=p["seconds"], inference_steps=8, shift=3.0, seed=seed),
                GenerationConfig(batch_size=1, audio_format="wav", use_random_seed=False, seeds=[seed]), save_dir=out)
            if not r.success:
                sys.exit(f"{n} take {k}: {r.error}")
            os.replace(r.audios[0]["path"], f"{out}/{n}_{k}.wav")
            print(f"MADE {n}_{k} in {time.time() - t:.0f}s", flush=True)


main()
