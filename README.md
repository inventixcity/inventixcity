<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/inventixcity/inventixcity/output/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/inventixcity/inventixcity/output/hero-light.svg">
  <img alt="A 64 by 64 pixel decision map drawn by inventixVM for a small classifier trained by ML-Framework. Amber pixels mark where the INT8 version of the model disagrees with the FP32 one." src="https://raw.githubusercontent.com/inventixcity/inventixcity/output/hero-dark.svg" width="100%">
</picture>

Every morning a GitHub Action builds two things I wrote in C and makes them work together.
[ML-Framework](https://github.com/inventixcity/ML-Framework) trains a small network on a fresh
two-moons dataset seeded with the date, then quantizes it to INT8.
[inventixVM](https://github.com/inventixcity/inventixVM) runs a guest program,
[`field.asm`](https://github.com/inventixcity/inventixVM/blob/main/examples/field.asm), that rasterizes
each checkpoint into its 64×64 framebuffer one row at a time. The amber pixels are where eight bits
changed the answer. Nothing in the picture is drawn by hand.
<sub>[today's run](https://github.com/inventixcity/inventixcity/actions/workflows/render.yml) · [the renderer](render/)</sub>

### Why that question

I build DermAI, an offline skin-lesion triage model for clinics in Pakistan that runs on budget
Android phones. Quantization is what makes it fit on the phone, and it is also where a melanoma flag can
quietly flip. My first full-INT8 build collapsed. The one I deploy has zero flag flips, because I
went and counted. This page asks the same question of a toy model every day.

### What I build

| | |
| --- | --- |
| [**inventixVM**](https://github.com/inventixcity/inventixVM) | 16-bit virtual machine in C: two-pass assembler, MMU with paging, an x64 JIT, a debugger and a headless framebuffer. It drew the picture above. |
| [**ML-Framework**](https://github.com/inventixcity/ML-Framework) | Machine learning in C11 with no dependencies: arena memory, reverse-mode autograd, AVX2/NEON GEMM and INT8 quantization. It trained the model above. |
| [**inventixdb**](https://github.com/inventixcity/inventixdb) | SQL and document database in C with a B+ tree pager, MVCC and its own query language. |
| [**exam-system**](https://github.com/inventixcity/exam-system) | Invigil, an online exam platform in Rust and Next.js. The server owns the clock and answers survive a dropped connection. [Live](https://invigil-ivory.vercel.app) |
| [**404-debug**](https://github.com/inventixcity/404-debug) | Runs your program, catches the traceback and explains it in plain language. |
| [**toralizer**](https://github.com/inventixcity/toralizer) | Sends any Linux program's TCP traffic through Tor with an `LD_PRELOAD` hook on `connect()`. |

### Private work

- **DermAI**: dermatology triage for low-resource clinics. A metadata-fused EfficientNet classifier plus an urgency model reimplemented in pure Dart, under two seconds on a budget phone.
- **hidayah**: a prayer companion that works with no signal. Prayer times, alarms that actually ring, the Qur'an with recitation and Urdu, qibla.
- **pos**: point of sale for several industries. Spring Boot, PostgreSQL and Redis behind Flutter till and back-office apps.
- **blushene**: storefront and admin for a Pakistani perfume brand. Next.js and Prisma, cash-on-delivery and wallet checkout, courier webhooks.
- **ride**: ride hailing and parcel delivery. A NestJS backend, two Flutter apps and a Next.js admin panel.
- **inventix-web**: the Inventix Technologies site, on Cloudflare Workers with Supabase.

<details>
<summary>Coursework and earlier projects</summary>
<br>

- [Student records in x86-64 assembly](https://github.com/inventixcity/Student-report-management-in-assembly-x86), Linux syscalls only
- [Load balancer on raw sockets](https://github.com/inventixcity/client-server-with-load-balancer-socket-programming) with TLS, health checks and rate limiting
- [AI lab suite](https://github.com/inventixcity/AI-Smart-City): A*, CSP with AC-3, simulated annealing, in PyQt5
- [Gym management on PostgreSQL](https://github.com/inventixcity/Gym-Management-System-using-Flet-and-Postgresql)
- [Heart disease](https://github.com/inventixcity/inventix-heart-disease-analytics), [dog breeds](https://github.com/inventixcity/dog-breed-detection) and [bulldozer prices](https://github.com/inventixcity/bulldozer-price-prediction) in notebooks
- [Handwritten DBMS notes](https://github.com/inventixcity/handwritten-database-notes)
- Java, C++ and Flutter apps from my first year: [bank](https://github.com/inventixcity/inventix-bank), [bus booking](https://github.com/inventixcity/bus-management-system), [fitness tracker](https://github.com/inventixcity/advanced-fitness-tracker), [word game](https://github.com/inventixcity/minescramble), [recipes](https://github.com/inventixcity/inventix-master-chef), [shopping list](https://github.com/inventixcity/inventix-shopping-cart)

</details>

<sub>Umer Fraz Ahmed · CS at COMSATS University Lahore</sub>
