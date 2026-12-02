# Generative media on Bubble

Use an AI assistant and Bubble MCP to add image, video or audio generation to an existing Bubble app. Start with a feature your users need: a shop owner uploads a photo and gets three listing images, a teacher saves narration to a lesson, or a designer turns two frames into a product video. The guides show the assistant how to fit that feature into the app's existing pages, permissions and records.

**Try the saved demos.** Watch a cinematic shot in Shiggsfield, compare product photos in OpenCanvas, or play two narrations in Soundloom. These Bubble pages use saved files and cost visitors no generation credits. [Open the gallery](https://fal-plugin-test.bubbleapps.io/version-test/studio_gallery) · [See the 15-second video recipe](examples/flux-pullback/README.md)

## Start with this prompt

> Read this repository's SKILL.md. I want [feature] on [page or existing record] in my Bubble development app. Inspect how the app already handles users, projects and files. Show me which records and workflows you would reuse. Recommend a small set of compatible models and choose a default. Prototype one result with me in ChatGPT within my agreed budget, then wire the accepted recipe into the app. Save the result on the right record and show me it still works after reload.

Download the repository from **Code → Download ZIP** or clone it. Give your assistant the folder, or attach the relevant Markdown guides and ask it to read the root skill. Connect Bubble MCP to an account with editor access. Connect fal separately in ChatGPT if you want to prototype there. The running Bubble app uses its own server-side key. [Skill](SKILL.md) · [Bubble setup and first integration](docs/bubble-integration.md) · [fal key setup](docs/fal-setup.md)

**Install the free web plugin.** Install **Generative Media with fal AI** in your Bubble app and enter your own fal key in its private settings. The Wise Bubbler released the plugin under MIT on November 18, 2026. An agent using Bubble MCP can install it by ID `1789043147994x526977149156458500`. fal bills your account for generation. [Install on Bubble](https://bubble.io/plugin/generative-media-with-fal-ai-1789043147994x526977149156458500) · [Set up the key](docs/fal-setup.md)

**Show progress while a job runs.** Version 1.1.0 adds a **Generation Loader** element that shows queue status, elapsed time and an optional estimate based on your own model timings. You can preview the loading states in the video studio without starting a generation. [Try the video studio](https://fal-plugin-test.bubbleapps.io/version-test/video_studio) · [Wire the loader](docs/plugin-and-storage.md#show-progress-with-generation-loader)

## What should the agent read?

| You want to… | Start here |
| --- | --- |
| Check every Bubble MCP edit before it runs in Claude Code or local Codex | [Activate the pre-change hook and test it with a read-only probe](references/pre-change-checks.md) |
| Create a fal key, put it in the correct environment, understand who pays | [fal and credentials](docs/fal-setup.md) |
| Connect Bubble MCP, inspect an app, and build one feature end to end | [Bubble integration](docs/bubble-integration.md) |
| Offer a few models with a sensible default, or browse a full catalog | [Model choices and defaults](docs/model-selection.md) |
| Decide when to create a job, update a record, keep variants or retry a failed save | [Copyable agent prompts](docs/agent-prompts.md) |
| Look up plugin actions, model inputs, result types, file limits and privacy | [Plugin and storage reference](docs/plugin-and-storage.md) |
| Understand how to map an approved result into real Bubble controls | [FLUX example](examples/flux-pullback/README.md) |

**Where do the files live?** A file uploaded through Bubble's uploader starts in that app's file storage. A newly generated file starts on fal. To retain it, the workflow copies the file into Bubble and saves the returned Bubble file reference on the owning record. You can then find it under **Data → File manager** in the matching Development or Live environment. A database field can also hold a remote URL, so seeing an image in a field alone doesn't tell you who hosts it. [Storage guide](docs/plugin-and-storage.md#where-the-bytes-live)

This repository contains instructions and public example settings. Each target app needs its own workflow and privacy checks, and fal charges the account that submits a live generation.

## Want me to build it with you?

I’m Shua Klein, The Wise Bubbler. I wrote this repo so you can build the workflow yourself. If you want a second pair of eyes or someone to deliver the app, here’s what I charge in USD.

| What you need | Price |
| --- | --- |
| A one-hour call to work through your idea or a blocker | $100 |
| Integrate and test a media workflow in an existing Bubble app | $500 |
| Build a complete Bubble app with one major integration | From $2,000. Allow about three weeks from kickoff. |
| An extra feature in that build | $500 each, once |
| Ongoing management after handoff | Optional, $1,000/month |

If you’ve already described the app to your assistant, ask it to **turn our conversation into a project brief and help me fill in Shua’s estimator**. You can see the estimate first and submit the brief if you’d like me to follow up. [Get a project estimate](https://forms.badabingapp.cc/wisebubbler/bubble-project-estimate)
