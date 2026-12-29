"""
What the code of an algorithm may use. This is not what keeps the system safe, as Python
can always be tricked from inside: the sandbox does that. It gives clear answers before a
run and makes the sandbox the second thing to break, not the first.
"""

MAX_CODE_LENGTH = 100_000

ENTRY = "algorithm"
"""The function that runs in every step"""

ALLOWED_MODULES = frozenset(
    """
    __future__ abc bisect collections copy dataclasses datetime decimal edge_sim_py enum
    fractions functools heapq itertools json logging loguru math mesa networkx numpy
    operator queue random re statistics string textwrap time types typing
    typing_extensions uuid
    """.split()
)

FORBIDDEN_NAMES = frozenset(
    """
    __builtins__ __import__ __loader__ __spec__ breakpoint compile delattr eval exec exit
    globals help input locals memoryview open quit vars
    """.split()
)

ALLOWED_DUNDERS = frozenset(
    f"__{name}__"
    for name in """
    abs add all and annotations bool call class contains delitem dict div doc enter eq
    exit float floordiv ge getattr getitem gt hash iadd init int isub iter le len lt mod
    module mul name ne neg next or post_init pow radd repr reversed rmul rsub setattr
    setitem slots str sub truediv version xor
    """.split()
)
"""The others are how Python code reaches what it was not given."""
