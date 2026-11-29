// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Minimal JSON support for weiler-datatool: a deterministic writer and a small reader (the build does not depend on
// a JSON library; Boost.JSON is not available in all supported Boost versions).

#include <boost/filesystem/path.hpp>
#include <iosfwd>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace weiler::datatool {

class JsonValue
{
public:
    enum class Kind
    {
        Null,
        Bool,
        Number,
        String,
        Array,
        Object
    };
    using Array = std::vector<JsonValue>;
    using Object = std::vector<std::pair<std::string, JsonValue>>;

    JsonValue() = default;
    static JsonValue makeBool(bool b);
    static JsonValue makeNumber(double n);
    static JsonValue makeString(std::string s);
    static JsonValue makeArray(Array a);
    static JsonValue makeObject(Object o);

    Kind kind() const { return kind_; }
    bool isNull() const { return kind_ == Kind::Null; }
    bool isArray() const { return kind_ == Kind::Array; }
    bool isObject() const { return kind_ == Kind::Object; }
    bool isNumber() const { return kind_ == Kind::Number; }
    bool isString() const { return kind_ == Kind::String; }

    double asNumber() const { return number_; }
    bool asBool() const { return kind_ == Kind::Bool ? bool_ : number_ != 0; }
    const std::string& asString() const { return string_; }
    /// Elements of an array (empty for other kinds)
    const Array& array() const { return array_; }
    /// Members of an object in file order (empty for other kinds)
    const Object& object() const { return object_; }

    /// Member of an object or nullptr
    const JsonValue* find(const std::string& key) const;
    /// Member of an object, throws std::runtime_error if missing
    const JsonValue& at(const std::string& key) const;
    /// Integer member (def if missing or not a number)
    long getInt(const std::string& key, long def = 0) const;
    /// String member (def if missing or not a string)
    std::string getString(const std::string& key, const std::string& def = {}) const;

private:
    Kind kind_ = Kind::Null;
    bool bool_ = false;
    double number_ = 0;
    std::string string_;
    Array array_;
    Object object_;
};

/// Parse JSON text, throws std::runtime_error with line information on errors
JsonValue parseJson(const std::string& text, const std::string& sourceName = "json");
JsonValue parseJsonFile(const boost::filesystem::path& file);

/// Writer for compact, line oriented JSON. Values inside one object or array are separated with ", "; newline()
/// starts the next value on a new line (used for long lists, one entry per line).
class JsonWriter
{
public:
    explicit JsonWriter(std::ostream& out) : out_(out) {}

    void beginObject();
    void endObject();
    void beginArray();
    void endArray();
    void key(const std::string& k);
    /// Write a preformatted value
    void raw(const std::string& value);
    void value(const std::string& s);
    void value(long n);
    void newline(unsigned indent);

    void field(const std::string& k, const std::string& s)
    {
        key(k);
        value(s);
    }
    void field(const std::string& k, const char* s)
    {
        key(k);
        value(std::string(s));
    }
    template<typename T>
    void field(const std::string& k, T n)
    {
        key(k);
        value(static_cast<long>(n));
    }

    static std::string quote(const std::string& s);

private:
    void prefix();
    struct Level
    {
        bool first = true;
        bool afterKey = false;
        bool newlineDone = false;
    };
    std::ostream& out_;
    std::vector<Level> stack_;
};

} // namespace weiler::datatool
