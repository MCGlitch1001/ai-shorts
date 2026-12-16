# The left-out answer (every retention Short)

The video says only true things and leaves **one obvious answer unsaid**. Viewers who know it type it in the
comments, and comments push the video. `engine/tools/leftout.py` checks this at every step.

## Three rules

1. **Never say anything false about the left-out fact, and never claim the list is complete or that something wins.** No "this is the only
   way", "the best", "the perfect way", "fastest", "safest", "easiest", "nothing else", "no other", "every time",
   "never fails", "you can't do it without", "there are three ways". These spread wrong information. This rule holds
   for **every** video, its title and its on-screen text, and the checks reject it.
2. **Never mention the gap.** No "one more way", "did I miss", "let me know", "or is it". The left-out thing is not
   said, shown, built, captioned, titled or tagged. It is simply absent.
3. **Leave out something obvious.** At least 6 in 10 casual players must know it. Not a number, a tick value, a
   command or a wiki detail.

## How to pick it: do this BEFORE writing the script

1. Write the one question the video answers: "How can you survive a long fall?"
2. Forget your research. Picture someone who plays casually and is asked that question. Write what they shout back,
   first thought first (3 or more).
3. Leave out the **first** answer (the second if the video cannot work without the first). Never go further down.
4. Write the script about everything else.

Save it as `left-out.json` in the project folder:

```json
{
 "question": "How can you survive a long fall?",
 "casual_answers": ["water bucket", "hay bale", "slime block"],
 "left_out": "water bucket",
 "also_called": ["water buckets", "bucket of water", "mlg"],
 "comment": "use a water bucket",
 "known_from": "first_days"
}
```

`known_from` is `first_days` (every new player meets it) or `famous` (seen in countless clips). If neither is true,
the answer is too obscure.

## Is it obvious enough? All four must be yes

- Would someone who has played for one week know it?
- Is it a thing with a name (item, block, mob, action)?
- Can the comment be typed in 6 words or fewer, with no explanation?
- Did it come to mind before you opened the wiki?

If any answer is no, choose a **more** obvious thing, not a cleverer one.

| The video is about | Leave out | Too small: never do this |
|---|---|---|
| surviving a long fall | water bucket | exact ticks to sneak before landing |
| keeping creepers away | cats | the block radius they flee at |
| getting rid of poison | milk | how long each poison level lasts |
| stopping mobs spawning in a base | torches | the light value per spawn attempt |
| trapping an enderman | a boat | which game version changed its hitbox |

## Saying it truthfully

| Do not write | Write |
|---|---|
| "A hay bale is the only way to survive this." | "A hay bale takes most of that damage." |
| "Slime is the best thing to land on." | "Land on slime and you bounce, unharmed." |
| "Beyond that, you die, and there are three fixes." | "Beyond that, you die. Watch a hay bale." |

**The truth test, sentence by sentence:** imagine a viewer who is thinking of the left-out answer reads it. Is the
sentence still true? If not, rewrite it. The checker prints a `WARN` for words such as "never", "always", "every",
"must" or "rarest": answer this question for each one.

Every claim still needs its line in `2-facts.md`.
