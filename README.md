# auditlab

**The contract review lab.** A terminal tool for the part of a smart contract review that happens before a finding is worth writing: is the target inside the program's published scope, has it been reported before, does it survive the five questions that kill most findings, and what does the program's own payout table pay for it.

This repository is the free half of auditlab: four commands that run with no key, no network and no dependencies. The other half, which reads the chain and writes the report, is the paid lab at **https://auditlab-dkm.pages.dev**.

**[Watch the demo](docs/demo/auditlab-promo-1920x1080.mp4)**: 70 seconds with sound, 5.9 MB MP4. GitHub opens its file page rather than a player; the download arrow there saves it, and it plays in any player. It runs `claims` against a chain, `gate` blocking a finding so the report is not written, and `callsim` showing the withdrawal the finding is about.

[<img src="docs/demo/poster.jpg" width="760" alt="auditlab in a terminal: the gate blocking a finding">](docs/demo/auditlab-promo-1920x1080.mp4)

```console
$ git clone https://github.com/bugshunter666/auditlab-preflight
$ cd auditlab-preflight
$ python3 -m auditlab gate --finding examples/preflight/finding.json
```

Python 3.9 to 3.13 and nothing else: no packages, no RPC endpoint, no compiler, no Foundry. `./install.sh` puts an `auditlab-preflight` command in `./.venv/bin` if you would rather have one.

---

## The four commands

### `gate`: the five questions a finding has to survive

Findings get rejected for five reasons: it was the intended behaviour, the harness was wrong, there was no path an attacker could take, it was out of scope, or somebody already reported it. `gate` requires an answer and evidence for each, and treats an empty evidence field as unanswered.

```console
$ auditlab-preflight gate --finding examples/preflight/finding.json
auditlab 1.0.0+preflight  gate

  clear      Is this the documented, intended behaviour of the contract?
             The documentation says the registrar records deposits for other accounts and never says it may spend them.
  clear      Could the harness, the fork or the test be wrong rather than the contract?
             The scenario runs against a fork of the deployed proxy, seeded by the same deposit path a user takes.
  clear      Is there a path an attacker can take, with the preconditions stated?
             Any holder of REGISTRAR_ROLE calls withdraw(amount) and receives the contract's ether, which is the sum of every registered account's deposit.
  clear      Is the affected asset inside the program's published scope?
             The proxy is in scope per scope.json; the implementation is reachable through it.
  clear      Is it already known: a prior audit, a disclosure, an open issue?
             The corpus has three known issues and none of them is this: the fee setter, a missing event, and a gas note.

the finding may be written up
[exit 0]
```

A `blocked` answer ends the finding. It is not a request to write more carefully:

```console
$ auditlab-preflight gate --finding examples/preflight/finding-blocked.json
auditlab 1.0.0+preflight  gate

  blocked    Is this the documented, intended behaviour of the contract?
             sweep is the documented owner escape hatch, named and explained in the contract's own comments.
  clear      Could the harness, the fork or the test be wrong rather than the contract?
             The scenario is correct.
  ...
blocked: intended
[exit 1]
```

![gate, every question clear](docs/shots/gate.png)
![gate, one question blocked](docs/shots/gate-blocked.png)

### `severity`: the program's table decides

Programs publish impact tiers and amounts. `severity` matches the finding's own wording against that table and prints the row it used with the overlap. When nothing matches it assigns no tier:

```console
$ auditlab-preflight severity --table examples/preflight/tiers.json --impact "direct loss of user funds"
auditlab 1.0.0+preflight  severity
  program        Example Registry
  table          https://example.org/impacts
  impact         direct loss of user funds

  tier           Critical
  amount         $50,000
  matched        "direct loss of user funds" (100% overlap)
[exit 0]

$ auditlab-preflight severity --table examples/preflight/tiers.json --impact "slow first page load"
auditlab 1.0.0+preflight  severity
  program        Example Registry
  table          https://example.org/impacts
  impact         slow first page load

  the matcher found no match in the published wording.
  This is not a severity judgment: the program's table decides, and a wording it
  uses differently from the finding is the likeliest reason for the miss.
[exit 3]
```

![severity, a match and a miss](docs/shots/severity.png)

### `scope`: in or out, before any work starts

`scope` keeps a program's published scope in a local file with `source_url` and `checked_at`, prints both, and answers one question about one target. It checks both directions: an asset the program lists as out of scope is refused as loudly as one it lists as in.

```console
$ auditlab-preflight scope --file examples/preflight/scope.json --check 0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512 --chain 31337
auditlab 1.0.0+preflight  scope
  target         0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512
  status         in scope
  testable       yes
  reason         listed in scope for Example Registry (the proxy and everything behind it)
[exit 0]

$ auditlab-preflight scope --file examples/preflight/scope.json --check 0x5FbDB2315678afecb367f032d93F642f64180aa3 --chain 31337
auditlab 1.0.0+preflight  scope
  target         0x5FbDB2315678afecb367f032d93F642f64180aa3
  status         out of scope
  testable       no
  reason         listed as out of scope for Example Registry (the implementation is in scope only through the proxy)
[exit 1]
```

![scope, one file answering both ways](docs/shots/scope.png)

### `duplicates`: what the corpus is worth

`duplicates` ranks the reports and disclosures you hold by term frequency against the finding, shows the passage that matched, and prints the size of the corpus. A thin corpus says so:

```console
$ auditlab-preflight duplicates --finding examples/preflight/finding.json --corpus examples/preflight/corpus
auditlab 1.0.0+preflight  duplicates
  corpus         1 document(s)
  threshold      20%
  matches        0

  the corpus is thin (1 document(s)): a miss here says very little

nothing in this corpus scored as similar; that is not a finding of novelty

  A corpus only holds what was put in it: this reduces the risk of a duplicate,
  it does not remove it.
[exit 0]
```

![duplicates, a corpus of one and no matches](docs/shots/duplicates.png)

---

## The paid half

Four more commands read the chain, and a fifth writes the document. Same exit codes as above.

### `custody`: the build, the chain and the verification record in one report

```console
auditlab 1.0.0  custody
  chain          31337
  address        0xe7f1725e7734ce288f8367e1bb143e90bb3f0512
  code           695 bytes (642 executable)
  metadata       51 bytes, solc 0.8.26, ipfs 122036261f556af62bb27f57644f670a081427815a2336a959a4ff064741a6edf025
  proxy          0xe7f1725e7734ce288f8367e1bb143e90bb3f0512
  implementation 0x5fbdb2315678afecb367f032d93f642f64180aa3
  build          bytecode identical, not certified out/RegistryV1.sol/RegistryV1.json (RegistryV1)
  commit         ac93377

CHECKS
  ok    proxy followed: EIP-1967 implementation 0x5fbdb2315678afecb367f032d93f642f64180aa3
  ok    artifact compiler matches the deployed code
  ok    build matches the chain: the artifact's deployed bytecode is identical to the live code

INCOMPLETE  what is missing
  - Sourcify check skipped (--no-sourcify)
  - the build was compared against the implementation, not the proxy address
```

The bytes match and the run still ends `INCOMPLETE`, listing the two links it could not check. `MATCH` is printed only when every link holds.

![custody, identical bytecode and still INCOMPLETE](docs/shots/custody.png)

An artifact with no commit is refused rather than certified:

```console
auditlab: an artifact without --commit cannot be certified: the build may come from a different tree. Pass --commit <sha>, or leave --artifact out and read the chain alone.
```

![custody, an artifact with no commit](docs/shots/custody-refuse.png)

### `claims`: documented sentences checked against the chain

```console
auditlab 1.0.0  claims
  protocol       Example Registry
  claims         3 (1 disagree)

  ok    C1  the owner is the deployer account
        chain says 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266
  ok    C2  the proxy admin is the same account as the owner
        chain says 0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266
  FAIL  C3  only the registrar account holds REGISTRAR_ROLE
        undocumented holder(s): 0x3c44cdddb6a900fa2b585dd299e03d12fa4293bc

1 claim(s) the chain does not support
```

![claims, a documented sentence the chain does not support](docs/shots/claims.png)

### `callsim`: what a call changes, before you claim it

```console
auditlab 1.0.0  callsim
  chain          31337
  fork block     latest
  steps          1 (0 not successful)

STEP 1  registrar -> 0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512 withdraw(uint256)
  note           one ether out of the proxy, as the registrar
  status         success, gas 35,765
  transaction    0x1de2a760657a391fab62bb1abe30c0ed5bd3a0b4f08673a541d6bbeb75151cb
  balance        balance:0xe7f1725e7734ce288f8367e1bb143e90bb3f0512  3000000000000000000 -> 2000000000000000000 (-1000000000000000000 wei)
  balance        balance:0x70997970c51812dc3a010c7d01b50e0d17dc79c8  1000000000000000000 -> 1999945661463977420 (+999945661463977420 wei)
```

![callsim, one call and the balance change it caused](docs/shots/callsim.png)

### `testgaps`

Lists the external and public functions no test calls, by ABI selector when you pass the artifact, by function name otherwise.

### `report`: a report whose reproduction runs

`report` refuses to run while the gate is blocked, then assembles the document from the scope verdict, the tier, the duplicate search, the five answers, and the output of the reproduction command it runs while writing. Below is that run for the worked example: three users deposit one ether each, then the registrar withdraws all three.

![report, the reproduction embedded in it](docs/shots/report.png)

---

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | the answer agrees with what was asked |
| `1` | it differs |
| `2` | the tool could not run |
| `3` | the answer is not a yes or a no, and a person has to decide |

`severity` exits `3` rather than inventing a tier. `scope` exits `1` for an asset the program lists as out of scope and `3` for one the file does not mention. `custody` exits `3` when the bytes match but a link could not be checked.

## Price and where to buy

The paid lab is **149 USD for the first 20 buyers, then 249 USD**, paid once. Not a subscription, not a hosted service.

Buy it, and read the current terms and payment route, at **https://auditlab-dkm.pages.dev**. Bug reports and questions for buyers go to the public tracker: https://github.com/bugshunter666/auditlab-issues/issues.

This repository is free and asks for no key. It opens no socket: there is no telemetry, no licence check and no network code in the four commands, and the dependency list is the Python standard library.

## Licence

Free to use, copy and modify for your own work, including paid audit and bounty work. No redistribution, no resale, no shipping a modified copy as a product. It is not an OSI open source licence; the full text is in [LICENSE](LICENSE). The paid lab has its own commercial licence.

## What it does not do

- It does not find vulnerabilities. `gate` asks the questions; the answers and the evidence are yours.
- It does not replace reading the contract.
- `duplicates` knows only the documents you give it, `severity` only the table you paste in, `scope` only the file you keep current.
- A clean gate is not proof that a finding is real.

## Tests

```console
$ python3 -m unittest discover -s tests
......................
----------------------------------------------------------------------
Ran 22 tests in 0.003s

OK
```

No network, no chain, no fixtures to download.

## How this repository was built

The source is the 1.0.0 tree of the paid lab with the paid half removed.

- **Unchanged:** `documents.py`, `duplicates.py`, `gate.py`, `scope.py`, `severity.py`.
- **Trimmed:** `cli.py` and `render.py` carry only the four commands and their output. `finding.py` holds the finding loader that the paid build keeps beside its report generator.
- **Written for this build:** `tests/test_preflight.py` collects the gate, scope, severity and duplicate tests that ship with the full lab and adds the finding-loader cases. `install.sh` and `pyproject.toml` install this package alone; the full lab also installs two sibling tools from their tags.
- **Screenshots:** taken from https://auditlab-dkm.pages.dev, where they are the output of real runs of the 1.0.0 build on a local chain. The `gate`, `severity`, `scope` and `duplicates` screenshots show commands you can run here yourself.
- **Demo video:** the horizontal cut of the 1.0.0 promo, `docs/demo/auditlab-promo-1920x1080.mp4`. The poster frame is taken from it.

The version string `1.0.0+preflight` marks this build, so output pasted from it is never mistaken for the full lab's.
