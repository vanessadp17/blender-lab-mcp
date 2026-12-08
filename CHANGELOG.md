# Changelog

## v0.3.0 - 2026-12-08

### Features
- blender: create cameras with real optics ([548889d](https://github.com/vanessadp17/blender-lab-mcp/commit/548889dae5a0d7f9e2a78d8f057bb47a01112f34))
- blender: aim cameras so a target lands at a frame offset ([4222ecf](https://github.com/vanessadp17/blender-lab-mcp/commit/4222ecf7ea322d2e78e8ee1f5cad75190580f6b9))
- mcp: add create_camera tool ([d92dab9](https://github.com/vanessadp17/blender-lab-mcp/commit/d92dab975adbd621c99ae09e24d3006653eabc72))
- bridge: allow a longer timeout for one call ([8dfa352](https://github.com/vanessadp17/blender-lab-mcp/commit/8dfa352c99acf28c04a0d8755c36ae873d3eeec1))
- config: add render_timeout ([3b55da3](https://github.com/vanessadp17/blender-lab-mcp/commit/3b55da332870dd6208c7e5a4981091c2199904e0))
- camera: add the image format registry ([35cdf8b](https://github.com/vanessadp17/blender-lab-mcp/commit/35cdf8bf46a516e0924b70cefb98a1efadd66fab))
- blender: store the aim on cameras ([5b1a7a3](https://github.com/vanessadp17/blender-lab-mcp/commit/5b1a7a3a154a88db93c579eaf682cc7d0235a968))
- blender: store the resolution on cameras ([63e05ad](https://github.com/vanessadp17/blender-lab-mcp/commit/63e05ad440251b1044c926f6ac5b7c81b2ffd77b))
- blender: render a camera to a numbered image and metadata ([a307a46](https://github.com/vanessadp17/blender-lab-mcp/commit/a307a467dd8318188230aa2442963711a0d12c67))
- mcp: add render_camera tool ([e587dcc](https://github.com/vanessadp17/blender-lab-mcp/commit/e587dccc8528b788e46680aa6033d73ff8493dd4))
- camera: load device profiles ([96ac15e](https://github.com/vanessadp17/blender-lab-mcp/commit/96ac15e25bab4741c4ffd416a96e42de5f5eec4e))
- camera: build profiles from photo exif ([f67b11b](https://github.com/vanessadp17/blender-lab-mcp/commit/f67b11b6fe3bca90203908418e9ce9c8d8559786))
- camera: save custom profiles ([68ee3c7](https://github.com/vanessadp17/blender-lab-mcp/commit/68ee3c74163741999a383325de81a891b9d481ef))
- blender: give cameras a real aperture ([80861f4](https://github.com/vanessadp17/blender-lab-mcp/commit/80861f49e775d7b86bbefb110ea5e683ab0cee88))
- blender: record the profile in render metadata ([c02e097](https://github.com/vanessadp17/blender-lab-mcp/commit/c02e0979872e0318adbb1ca949324fcfdb7b6645))
- mcp: create cameras from device profiles ([a5e8f5f](https://github.com/vanessadp17/blender-lab-mcp/commit/a5e8f5fdcfb07bd9bf6b7077bc96eee705e20db3))
- assets: add google pixel profiles ([32c3062](https://github.com/vanessadp17/blender-lab-mcp/commit/32c306261ccaa23f516d14dbfb4af5eb1c38f1fc))
- assets: add samsung galaxy profiles ([e83c996](https://github.com/vanessadp17/blender-lab-mcp/commit/e83c996fed1f39206153b9c816916a4e1b642651))
- assets: add apple iphone profiles ([1bb205e](https://github.com/vanessadp17/blender-lab-mcp/commit/1bb205e34982682bbd4a185021a02ee43810116e))

### Other
- mcp: aim a camera at a table through headless blender ([6c6fb41](https://github.com/vanessadp17/blender-lab-mcp/commit/6c6fb4193237dd1c56cb746b54b201a65a27c365))
- adr: add camera decision ([34d3193](https://github.com/vanessadp17/blender-lab-mcp/commit/34d319363d132f3b65a37cd811b30ec414d55a45))
- describe objects and cameras in the readme status ([b85cab5](https://github.com/vanessadp17/blender-lab-mcp/commit/b85cab5512cffb3731371a1cc2b1ce8fb2770552))
- mcp: render a camera through headless blender ([40af76e](https://github.com/vanessadp17/blender-lab-mcp/commit/40af76ec7b659a6bf396025923a32b68eea56aeb))
- adr: add render decision ([aa8bbf3](https://github.com/vanessadp17/blender-lab-mcp/commit/aa8bbf3aa4a34fa4a0d5ef7253b5b66b7b7d6e80))
- mcp: render through a device profile in headless blender ([23b7da9](https://github.com/vanessadp17/blender-lab-mcp/commit/23b7da97f539f6583025114455fb85d7aa52eae3))
- adr: add device profile decision ([3e8fbda](https://github.com/vanessadp17/blender-lab-mcp/commit/3e8fbda857cfa283dfc3c9fd32fb4e4ab2d5563c))
- add project status ([24cd641](https://github.com/vanessadp17/blender-lab-mcp/commit/24cd641739353765ddd6f91da06128d5dd277b1e))
- move project status into docs ([89f7d92](https://github.com/vanessadp17/blender-lab-mcp/commit/89f7d921f9529a5ac88b4b5e43004c588872e74f))
- deps-dev: measure branch coverage of src and scripts ([4310b9d](https://github.com/vanessadp17/blender-lab-mcp/commit/4310b9d738efd510b1dd15b6030e38ab9a9a1963))
- gate merged coverage and diff coverage ([d231e90](https://github.com/vanessadp17/blender-lab-mcp/commit/d231e90ccfb731915e8a63c2c83d2b48d6133715))
- blender: split create_camera into helpers ([3c659a7](https://github.com/vanessadp17/blender-lab-mcp/commit/3c659a7b8ac6ceb3329d9e828d6a15381d0ce127))
- ci: look up check_text reasons by category ([c35e2d2](https://github.com/vanessadp17/blender-lab-mcp/commit/c35e2d2132307f8f8aa55f2150f17fa0c50b95d7))
- mcp: register tools in groups and extract helpers ([97d7a50](https://github.com/vanessadp17/blender-lab-mcp/commit/97d7a501674bb587de431d1c7af6d10a887df783))
- deps-dev: enable ruff complexity rules ([610df26](https://github.com/vanessadp17/blender-lab-mcp/commit/610df265697df2e1285c24526c797b62dc722151))
- deps-dev: enable ruff cleanup and safety rules ([53c9dc2](https://github.com/vanessadp17/blender-lab-mcp/commit/53c9dc237c3bf02d916feb787d6be57db78ea8ef))
- blender: extract camera properties and report helpers ([21bb9c9](https://github.com/vanessadp17/blender-lab-mcp/commit/21bb9c9ba8b3df0d2adeaff5e1429c12cb7c6280))
- deps-dev: check function length with lizard ([8fa08bd](https://github.com/vanessadp17/blender-lab-mcp/commit/8fa08bd470d3eb0c3c4bd4ed6d6a25153c77cab8))
- deps-dev: type check src strictly ([9eeb03e](https://github.com/vanessadp17/blender-lab-mcp/commit/9eeb03ed3933f169dbfe815f946d7f258e049959))
- add quality gate rules for agents ([6c20800](https://github.com/vanessadp17/blender-lab-mcp/commit/6c208002988ed2840523fc5a90c6e30ddfebe336))
- blender: cover a target with corners behind the camera ([ad6576c](https://github.com/vanessadp17/blender-lab-mcp/commit/ad6576c5fcfcab2589a284646dd5d627c2578299))
- blender: split render_image and create_camera further ([853cfeb](https://github.com/vanessadp17/blender-lab-mcp/commit/853cfeb2aed5c83fb99d766119534725f7d5b20e))
- limit function size by lines of code in lizard ([b71845a](https://github.com/vanessadp17/blender-lab-mcp/commit/b71845a2ae40e47cc141d56cc802c59072b3f9f2))

## v0.2.0 - 2026-12-07

### Features
- blender: build true-size boxes from mesh data ([2e1fda9](https://github.com/vanessadp17/blender-lab-mcp/commit/2e1fda9e81b795f5cfa3a7582bead48b23251c6e))
- mcp: add create_object tool in millimetres ([55055ee](https://github.com/vanessadp17/blender-lab-mcp/commit/55055eeb71673279fcb2edb8dd3cb8c0e79e12b3))
- blender: build true-size cylinders from mesh data ([7aa6d40](https://github.com/vanessadp17/blender-lab-mcp/commit/7aa6d40740c4a336e632bb151c7fea2fb3a52ba3))
- mcp: add cylinder shape to create_object ([539b584](https://github.com/vanessadp17/blender-lab-mcp/commit/539b5842e796547aec4e7f718ed0631109ddcfca))
- blender: parent new objects without moving them ([c1e9b3e](https://github.com/vanessadp17/blender-lab-mcp/commit/c1e9b3ee76ff932d5d5bb3043d087c615ada93bd))
- mcp: add parent_name to create_object ([5dd5496](https://github.com/vanessadp17/blender-lab-mcp/commit/5dd5496131daae75d3d72cc3ac2a54eba360cf8c))
- blender: store a label on new objects ([4d078eb](https://github.com/vanessadp17/blender-lab-mcp/commit/4d078ebd65ade81c649440b5f7063ec712c21a7c))
- mcp: add label to create_object ([4e16107](https://github.com/vanessadp17/blender-lab-mcp/commit/4e161074ca491ffa10ffb2d2b281b194103d836c))

### Fixes
- release: find the last tag across all branches ([9951f9d](https://github.com/vanessadp17/blender-lab-mcp/commit/9951f9d8e8be6b519e26f44d19af1bb039f6479a))

### Other
- require status checks on main ([322aba6](https://github.com/vanessadp17/blender-lab-mcp/commit/322aba6829d48a8c5b5cdd0af48b6788bc12ebd3))
- use worktrees for parallel agent work ([df79a17](https://github.com/vanessadp17/blender-lab-mcp/commit/df79a17a6a10decc6a741bd8b1fe108accb168a1))
- mcp: build a cylinder through headless blender ([622791e](https://github.com/vanessadp17/blender-lab-mcp/commit/622791e1b5f5b2b2ead985cabf841683124ed71b))
- adr: add cylinder shape decision ([07249a6](https://github.com/vanessadp17/blender-lab-mcp/commit/07249a606f0c9191d1568a54ae74769ae7e31992))
- release: ignore git variables inherited from hooks ([47ebdbf](https://github.com/vanessadp17/blender-lab-mcp/commit/47ebdbf7d9cc7940ea930c05db65cb4ff29bdc82))
- mcp: parent a leg to a table top in headless blender ([a46f6df](https://github.com/vanessadp17/blender-lab-mcp/commit/a46f6dfd22a79a0075ea16465de58514fa5671be))
- adr: add parenting decision ([1488e38](https://github.com/vanessadp17/blender-lab-mcp/commit/1488e383e9d3597b7057ca069c26a6e94186447f))
- mcp: label a table and its leg in headless blender ([bb5ee27](https://github.com/vanessadp17/blender-lab-mcp/commit/bb5ee275520741c496c395e0ae9bd3d29807d491))
- adr: add labels decision ([8c89bbc](https://github.com/vanessadp17/blender-lab-mcp/commit/8c89bbcddf0f876be5fcbfff6f9119c0e935992c))

## v0.1.0 - 2026-12-07

### Features
- config: add settings for asset and output paths ([e51f3e9](https://github.com/vanessadp17/blender-lab-mcp/commit/e51f3e9e3a1e98d8b56385cf735398d337dcbea0))
- bridge: add blender lab socket client ([c4d3537](https://github.com/vanessadp17/blender-lab-mcp/commit/c4d3537bb3f0a4ee912e7e4ee64f4f8131ead199))
- blender: add probe snippet ([4492a72](https://github.com/vanessadp17/blender-lab-mcp/commit/4492a726c279f86c8f41a52e34531f9c5b20a9e4))
- bridge: add snippet builder for blender-side code ([bf585e9](https://github.com/vanessadp17/blender-lab-mcp/commit/bf585e92e7acb96c64ff504d5604a8d2df04143c))
- mcp: add server with ping status and execute tools ([8579c9a](https://github.com/vanessadp17/blender-lab-mcp/commit/8579c9a324664ae5064a35913df9aa8e232952c9))
- cli: add blab entrypoint with serve and version ([b47d5ed](https://github.com/vanessadp17/blender-lab-mcp/commit/b47d5ed201738382a465f71bf425629624381fea))

### Fixes
- ci: check commit message files under the git dir ([58732fd](https://github.com/vanessadp17/blender-lab-mcp/commit/58732fd8feef5ac59a2e1a438a47f9b6d811ff16))
- ci: pin setup-uv to an exact release ([cb5967c](https://github.com/vanessadp17/blender-lab-mcp/commit/cb5967c61c0ff115e6f7a5d46d429b65b2e6a92c))
- ci: skip the bpy tier at collection when bpy is absent ([dd6a967](https://github.com/vanessadp17/blender-lab-mcp/commit/dd6a967875fbef68746b4b52e0fa0cd3b50d9446))

### Other
- initial commit ([529afd5](https://github.com/vanessadp17/blender-lab-mcp/commit/529afd59f41acc7cc815bd8f2c2feb04e38a5f0a))
- add uv project pinned to python 3.13 ([4e319ba](https://github.com/vanessadp17/blender-lab-mcp/commit/4e319bac88546414bfad7f5b080723b8db574a48))
- configure ruff basedpyright and pytest ([5a8825d](https://github.com/vanessadp17/blender-lab-mcp/commit/5a8825dd17f85c04d96e15159490dcd66e591503))
- adr: add decision records 0001-0018 ([3bb8196](https://github.com/vanessadp17/blender-lab-mcp/commit/3bb8196cca866784bc660fd69216611bd7a97c2f))
- add tier markers applied by folder ([c1eef5f](https://github.com/vanessadp17/blender-lab-mcp/commit/c1eef5f959a8ccd394db317e292ac4d90c9f9444))
- add bpy and integration smoke tests ([a5a710b](https://github.com/vanessadp17/blender-lab-mcp/commit/a5a710bc3119c745a70cf28a779b433000a7f5e8))
- add conventions checker for titles branches and commits ([df37099](https://github.com/vanessadp17/blender-lab-mcp/commit/df37099266dd3beab2728429c942c7e85a3aee2c))
- add text hygiene checker for invisible characters and emojis ([c6b155d](https://github.com/vanessadp17/blender-lab-mcp/commit/c6b155da8bd8f421f30e8f1646bd528235677bba))
- add adr checker and marker ([2cac027](https://github.com/vanessadp17/blender-lab-mcp/commit/2cac027fbea50b603d9c3f884008c168609873ae))
- add release script for versions and changelog ([5f7c1d6](https://github.com/vanessadp17/blender-lab-mcp/commit/5f7c1d6788a75eb6feaebc16b950543ac0ec68a9))
- vendor blender lab add-on 1.0.3 ([3dec1c1](https://github.com/vanessadp17/blender-lab-mcp/commit/3dec1c18aafa6d219e0060b4744c9402f376fb5c))
- add reusable setup actions ([1b2ab79](https://github.com/vanessadp17/blender-lab-mcp/commit/1b2ab79e7d3588231fa9e9903e4e5502e112d900))
- allow deps-dev scope for dependabot ([89bf71f](https://github.com/vanessadp17/blender-lab-mcp/commit/89bf71f4763a8d6b2382290edf2e671ed3eef31b))
- add reusable lint test and conventions workflows ([86be467](https://github.com/vanessadp17/blender-lab-mcp/commit/86be46761006ff7bdb45ecdfa9348b2356b7dc05))
- add release workflow ([4a46720](https://github.com/vanessadp17/blender-lab-mcp/commit/4a467204ca65576c20d116fd54f0fb510d84fd6a))
- add rulesets dependabot config and pr template ([f505693](https://github.com/vanessadp17/blender-lab-mcp/commit/f505693c3e9f74795b5230ec0db300bfd3e33be3))
- add pre-commit hooks ([53a1402](https://github.com/vanessadp17/blender-lab-mcp/commit/53a1402ae2a310b775fcb553e4aefdf593b2fdd5))
- add readme contributing guide and agent rules ([9f342ae](https://github.com/vanessadp17/blender-lab-mcp/commit/9f342ae0e948d771d8bb4e435e5979b099d6dbee))
- add claude code and mcp project config ([f5e55de](https://github.com/vanessadp17/blender-lab-mcp/commit/f5e55de73b1d2cc3b96eead362a3839a7c291755))
- assets: add assets directory ([96614f1](https://github.com/vanessadp17/blender-lab-mcp/commit/96614f1edf3ecb3b55821dc0fc36a49ac239de2e))
