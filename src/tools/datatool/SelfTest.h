// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Self test of the packer: synthetic source trees in all entry types are packed, loaded again with libsiedler2 and
// compared pixel by pixel (player layer included); BOB round trip via getBody/getOverlay; copy rules; rejected
// inputs. Optionally the writers are also checked on a folder with original data (nothing of it is kept).

#include <boost/filesystem/path.hpp>
#include <iosfwd>

namespace weiler::datatool {

struct SelfTestOptions
{
    /// Work folder (default: a new temporary folder)
    boost::filesystem::path work;
    /// Keep the work folder (synthetic source tree in work/src, packed data in work/out)
    bool keep = false;
    /// Game data folder: also write every archive of it with the writers of the packer, load it again and compare
    boost::filesystem::path original;
    bool verbose = false;
};

/// Run the self test, prints failures and a summary line "selftest: N checks, M failed". Returns the exit code.
int runSelfTest(const SelfTestOptions& options, std::ostream& out);

} // namespace weiler::datatool
