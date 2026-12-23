"""fused_image_v5.py (build wfsens3): far-RAM image for the fused wirefab + S-Core build with ONE JOB PER ID (adapter wf_sc_adapter_v4). Layout of fused_image_v4.py (build wfgps6), one script and one window per job:
 job 0 = id 0: sens_peak_v1.s (peak hold, motor speed),  job 1 = id 1: sens_ema_v1.s shift 2 (temperature),  job 2 = id 2: the same code (clone) shift 3 (pressure),  job 3 = id 3: the same code shift 1.
 Each job has its own class (clones share the code, each has its own window), the window holds 3 input words (the sensorpack word, the state Y or P, the flag n) and 3 output words (answer, new state, n); the header says 1 input word and 1 output word (what the adapter uses);
 the script of the job: library, regions and windows of all classes, code, the job's window image, submit, wait, SAVE the answer word to RESULTS, SAVE the new state (2 words) back to the input words 1, 2 of the job's window image (so the next word of that id finds it).
 Scripts at SCRIPT0 + 0x80 * job, images from IMAGES, results at RESULTS (shared by all jobs).  usage: python3 fused_image_v5.py out.txt [CORE=path to the core repository's s-core folder in the environment]"""
import sys, os
CORE = os.environ.get('CORE') or next(p for p in (os.path.expanduser('~/Imago-Unicell-score/s-core'), '/home/claude/imago-unicell/s-core') if os.path.isdir(p))
sys.path.insert(0, CORE)
import progs, jobio as J, batch as B
SCRIPT0, STRIDE, IMAGES, RESULTS = 0x100, 0x80, 0x400, 0x1000
HERE = os.path.dirname(os.path.abspath(__file__))
JOBS = [('senspeak', 'sens_peak_v1.s', 0, None), ('sensema', 'sens_ema_v1.s', 2, None), ('sensema', 'sens_ema_v1.s', 3, 1), ('sensema', 'sens_ema_v1.s', 1, 1)]     # (kind, program, shift = job arg, clone of class)
IDJOB = {0: 0, 1: 1, 2: 2, 3: 3}                      # id -> job; other ids -> job 0 (never reach the S-Core when the front end's JOBMASK is 0x000F)
def build():
    for kind, fn in (('senspeak', 'sens_peak_v1.s'), ('sensema', 'sens_ema_v1.s')):
        p = os.path.join(HERE, '..', 'jobs', fn)
        progs.register(kind, p if os.path.exists(p) else os.path.join(HERE, 'programs', fn), expect='iss', out=3, imem=1024, dsh=256, check=False, replace=True)
    jobs = [J.Job(cid, kind, [0, 0, 0], 3, arg=sh, clone_of=cl, hdr_out_len=1) for cid, (kind, fn, sh, cl) in enumerate(JOBS)]
    link = J.build_link(jobs, shared_words=256, code_words=1024); lay = B.Layout(IMAGES); wins = []; ws = []
    code_a = lay.put(link.words)
    for j in jobs:
        base = J.window_base(link, j); img = [0] * j.window_words
        for a, v in J.prepare(link, j).items(): img[a - base] = v
        img[J.F_IN_LEN] = 1; wa = lay.put(img); wins.append((j, base, wa))
    for n, (j, base, wa) in enumerate(wins):
        sc = B.Script()
        if link.lib[1]: sc.library(*link.lib)
        for cid, k in sorted(link.classes.items()):
            sc.region(cid, k['cbase'], k['clen'], k['dlen'])
            if k['win'] and k['win'][1]: sc.window(cid, *k['win'])
        sc.load_code(0, code_a, len(link.words)); sc.load_data(base, wa, j.window_words)
        sc.submit(0, link.classes[j.cid]['entry'], j.cid); sc.wait(300)
        sc.save(base + j.out_off, RESULTS, 1); sc.save(base + j.out_off + 1, wa + j.in_off + 1, 2); sc.end(0x600D + n)
        at = SCRIPT0 + STRIDE * n; assert len(sc) <= STRIDE and at + len(sc) <= IMAGES, (n, len(sc)); lay.put(sc.words(), at=at)
    assert lay.next < RESULTS, lay.next
    d = dict(image=lay.image, results=RESULTS, link=link, jobs=jobs, win_addr=[w[2] for w in wins], code_a=code_a)
    d['in_base'] = [wa + j.in_off for (j, base, wa) in wins]; d['len_a'] = [i - j.in_off + 1 for i, j in zip(d['in_base'], jobs)]; d['script'] = [SCRIPT0 + STRIDE * n for n in range(len(jobs))]
    for la in d['len_a']: assert d['image'][la] == 1 and d['image'][la + 2] == 1
    return d
def packed(d, idjob=IDJOB):
    """the parameter vectors of wf_sc_adapter_v4 as Verilog literals"""
    nj = len(d['jobs']); pj = lambda bits, vals: "%d'h%x" % (16 * bits, sum((v & ((1 << bits) - 1)) << (bits * i) for i, v in enumerate(vals)))
    idj = [idjob.get(i, 0) for i in range(16)]; pad = lambda v: (v + [v[0]] * 16)[:16]
    return dict(IDJV=pj(4, idj), INBV=pj(21, pad(d['in_base'])), LENV=pj(21, pad(d['len_a'])), SCRV=pj(21, pad(d['script'])))
if __name__ == '__main__':
    d = build()
    with open(sys.argv[1], 'w') as f:
        for a in sorted(d['image']): f.write('%x %x\n' % (a, d['image'][a]))
    print('jobs=%d in_base=%s len_a=%s script=%s results=%d lines=%d code words=%d windows=%s' % (len(d['jobs']), d['in_base'], d['len_a'], d['script'], d['results'], len(d['image']), len(d['link'].words), [j.window_words for j in d['jobs']]))
    for k, v in packed(d).items(): print(k, v)
