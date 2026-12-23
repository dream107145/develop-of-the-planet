class RuleError(Exception):
    """A command or transfer the rules reject. `code` follows the API error names in doc 06."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail
