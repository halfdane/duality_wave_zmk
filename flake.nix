{
  description = "duality_wave_zmk - ZMK firmware for the duality_wave split keyboard";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = nixpkgs.legacyPackages.${system};
        toolchain = pkgs.gcc-arm-embedded-13;
        python = pkgs.python3.withPackages (ps: with ps; [
          west
          pyelftools
          pyyaml
          pykwalify
          canopen
          packaging
          progress
          anytree
          intelhex
          colorama
          psutil
          pyserial
          ply
          jsonschema
          protobuf
          grpcio-tools
          pytest
        ]);
        # setuptools dropped pkg_resources, which the nanopb generator of the ZMK Studio build still imports
        pkgResourcesShim = pkgs.writeTextDir "pkg_resources.py" ''
          import importlib
          import os


          def resource_filename(package, resource):
              return os.path.join(os.path.dirname(importlib.import_module(package).__file__), resource)
        '';
      in
      {
        devShells.default = pkgs.mkShell {
          packages = [
            python
            toolchain
            pkgs.usbutils
            pkgs.tio
            pkgs.go-task
            pkgs.git
            pkgs.cmake
            pkgs.ninja
            pkgs.dtc
            pkgs.keymap-drawer
          ];
          env = {
            ZEPHYR_TOOLCHAIN_VARIANT = "gnuarmemb";
            GNUARMEMB_TOOLCHAIN_PATH = "${toolchain}";
            PYTHONPATH = "${pkgResourcesShim}";
          };
          shellHook = ''
            echo "duality_wave_zmk dev shell"
            echo "  task setup      fetch ZMK and Zephyr (once, needs network)"
            echo "  task gen        regenerate the physical layout and matrix transform"
            echo "  task check      fast checks (generated layout is current, unit tests)"
            echo "  task test       check, then build every firmware in build.yaml"
            echo "  task left       build if needed, then flash the left half"
            echo "  task right      build if needed, then flash the right half"
            echo "  task reset      build if needed, then flash the settings reset"
            echo "  task draw       draw the keymap into docs/keymap.svg and docs/overview.svg"
          '';
        };

        formatter = pkgs.nixfmt-tree;
      });
}
