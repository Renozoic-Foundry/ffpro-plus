# Third-party notices

The hook trampolines (`runtime/hook.c`), the spare-output limits (`runtime/coils.c`) and the Insider Connected gate
(`runtime/insider.c`) follow designs in the Pinball Asset Decryptor's mode runtime
(https://github.com/davidvanderburgh/pinball-asset-decryptor, `tools/spike2_emu/modes/sdk/pad_mode_runtime.c`).
The code here was written for this project; the Pinball Asset Decryptor is not included or needed. Its license:

```
MIT License

Copyright (c) 2026 David Vanderburgh

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## The Windows app (`ffpro-plus.exe`)

The released exe is the app in `gui/` and the patcher packed by PyInstaller (https://pyinstaller.org). It contains:
- the Python 3.13 runtime and standard library, under the Python Software Foundation License;
- Tcl/Tk 8.6, under the Tcl/Tk license (BSD-style);
- PyInstaller's bootloader, under the GPL 2.0 with PyInstaller's exception, which allows it in programs under any
  license;
- the Sun Valley ttk theme (sv-ttk 2.6.1, https://github.com/rdbende/Sun-Valley-ttk-theme), under the MIT license
  below. The app also runs without it, in Windows' own look.

Their license texts are at https://docs.python.org/3/license.html, https://www.tcl.tk/software/tcltk/license.html and
https://github.com/pyinstaller/pyinstaller/blob/develop/COPYING.txt.

sv-ttk's license:

```
MIT License

Copyright (c) rdbende <rdbende@proton.me>

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
