# Changelog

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
