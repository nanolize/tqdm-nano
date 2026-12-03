import numpy as np
import pandas as pd

from tqdm.auto import tqdm

df = pd.DataFrame(np.random.randint(0, 100, (100000, 6)))

# registers `progress_apply`, `progress_map` and the like on the pandas classes
tqdm.pandas(desc="my bar!")

df.progress_apply(lambda x: x**2)
