"""The options the admin page can change. Each can still start from its environment variable; a saved value wins.
Options marked restart are SGLang server flags: they apply the next time the SGLang child process starts
(`POST /admin/restart`, a weights update or a service restart)."""

from engine import HF_REPO
from settings import Setting

SETTINGS = [
    Setting("update_check_hours", "Check for updates every (hours)", "float", 6.0, "SERVICE_UPDATE_CHECK_HOURS", 0, 720,
            help="0 = only when you press Check now. Compares the Hub revision with the last one downloaded here"),
    Setting("max_inflight", "Calls allowed to wait for the model", "int", 0, "SERVICE_MAX_INFLIGHT", 0, 10000,
            help="Per service; more get 429. 0 = 4. SGLang batches the calls itself"),
    Setting("max_body_mb", "Largest request (MB)", "int", 512, "SERVICE_MAX_BODY_MB", 1, 4096,
            help="A bigger request gets 413. A document of hundreds of pages is many MB of base64 images"),
    Setting("model_path", "Model", "text", HF_REPO, "SERVICE_MODEL_PATH", restart=True, blank=False,
            help="A Hugging Face repository or a folder inside the container. The Updates card follows baidu/Unlimited-OCR-2 only"),
    Setting("mem_fraction", "GPU memory share for the model", "float", 0.7, "SERVICE_MEM_FRACTION", 0.1, 0.95, restart=True,
            help="SGLang --mem-fraction-static. Lower it if the GPU is shared or loading runs out of memory"),
    Setting("max_running", "Requests SGLang runs at once", "int", 64, "SERVICE_MAX_RUNNING", 1, 1024, restart=True,
            help="SGLang --max-running-requests"),
    Setting("max_prefill_tokens", "Prefill tokens per step", "int", 2048, "SERVICE_MAX_PREFILL_TOKENS", 256, 65536, restart=True,
            help="SGLang --max-prefill-tokens. Lower saves memory on long documents"),
    Setting("page_window", "Pages per window", "int", 10, "SERVICE_PAGE_WINDOW", 0, 1000, restart=True,
            help="Very long documents are parsed in windows of this many pages. 0 = the whole document in one window. Smaller windows save memory but merge content across pages worse"),
    Setting("max_page_tokens", "Output tokens per page (cap)", "int", 20000, "SERVICE_MAX_PAGE_TOKENS", 1, 100000, restart=True,
            help="Stops a page that never ends"),
    Setting("sam_bias_mb", "Attention bias chunk (MB)", "int", 64, "SERVICE_SAM_BIAS_MB", 1, 2048, restart=True,
            help="Baidu's default of 512 can run out of memory in one allocation; 64 gives the same result with a lower peak"),
    Setting("warm", "Start SGLang with the service", "bool", True, "SERVICE_WARM", restart=True,
            help="Off = start it with POST /admin/restart. Loading downloaded weights takes minutes; admin Download installs about 7 GB"),
]
