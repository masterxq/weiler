// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "Json.h"
#include <boost/filesystem/fstream.hpp>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <iterator>
#include <ostream>
#include <stdexcept>

namespace weiler::datatool {

JsonValue JsonValue::makeBool(bool b)
{
    JsonValue v;
    v.kind_ = Kind::Bool;
    v.bool_ = b;
    return v;
}

JsonValue JsonValue::makeNumber(double n)
{
    JsonValue v;
    v.kind_ = Kind::Number;
    v.number_ = n;
    return v;
}

JsonValue JsonValue::makeString(std::string s)
{
    JsonValue v;
    v.kind_ = Kind::String;
    v.string_ = std::move(s);
    return v;
}

JsonValue JsonValue::makeArray(Array a)
{
    JsonValue v;
    v.kind_ = Kind::Array;
    v.array_ = std::move(a);
    return v;
}

JsonValue JsonValue::makeObject(Object o)
{
    JsonValue v;
    v.kind_ = Kind::Object;
    v.object_ = std::move(o);
    return v;
}

const JsonValue* JsonValue::find(const std::string& key) const
{
    for(const auto& member : object_)
    {
        if(member.first == key)
            return &member.second;
    }
    return nullptr;
}

const JsonValue& JsonValue::at(const std::string& key) const
{
    const JsonValue* v = find(key);
    if(!v)
        throw std::runtime_error("missing JSON member '" + key + "'");
    return *v;
}

long JsonValue::getInt(const std::string& key, long def) const
{
    const JsonValue* v = find(key);
    return (v && (v->isNumber() || v->kind() == Kind::Bool)) ? std::lround(v->isNumber() ? v->number_ : v->bool_)
                                                              : def;
}

std::string JsonValue::getString(const std::string& key, const std::string& def) const
{
    const JsonValue* v = find(key);
    return (v && v->isString()) ? v->string_ : def;
}

namespace {
class Parser
{
public:
    Parser(const std::string& text, const std::string& name) : s_(text), name_(name) {}

    JsonValue parseDocument()
    {
        JsonValue v = parseValue();
        skipSpace();
        if(pos_ != s_.size())
            fail("unexpected trailing characters");
        return v;
    }

private:
    [[noreturn]] void fail(const std::string& what) const
    {
        unsigned line = 1;
        for(size_t i = 0; i < pos_ && i < s_.size(); ++i)
            line += s_[i] == '\n' ? 1 : 0;
        throw std::runtime_error(name_ + ":" + std::to_string(line) + ": " + what);
    }

    void skipSpace()
    {
        while(pos_ < s_.size() && (s_[pos_] == ' ' || s_[pos_] == '\t' || s_[pos_] == '\n' || s_[pos_] == '\r'))
            ++pos_;
    }

    bool consume(char c)
    {
        skipSpace();
        if(pos_ < s_.size() && s_[pos_] == c)
        {
            ++pos_;
            return true;
        }
        return false;
    }

    void expect(char c)
    {
        if(!consume(c))
            fail(std::string("expected '") + c + "'");
    }

    bool consumeWord(const char* word)
    {
        const std::string w(word);
        if(s_.compare(pos_, w.size(), w) == 0)
        {
            pos_ += w.size();
            return true;
        }
        return false;
    }

    std::string parseString()
    {
        expect('"');
        std::string out;
        while(true)
        {
            if(pos_ >= s_.size())
                fail("unterminated string");
            const char c = s_[pos_++];
            if(c == '"')
                break;
            if(c != '\\')
            {
                out += c;
                continue;
            }
            if(pos_ >= s_.size())
                fail("unterminated escape");
            const char e = s_[pos_++];
            switch(e)
            {
                case '"': out += '"'; break;
                case '\\': out += '\\'; break;
                case '/': out += '/'; break;
                case 'b': out += '\b'; break;
                case 'f': out += '\f'; break;
                case 'n': out += '\n'; break;
                case 'r': out += '\r'; break;
                case 't': out += '\t'; break;
                case 'u':
                {
                    if(pos_ + 4 > s_.size())
                        fail("bad unicode escape");
                    const unsigned cp = std::stoul(s_.substr(pos_, 4), nullptr, 16);
                    pos_ += 4;
                    // Basic multilingual plane only (enough for the hand written files)
                    if(cp < 0x80)
                        out += static_cast<char>(cp);
                    else if(cp < 0x800)
                    {
                        out += static_cast<char>(0xC0 | (cp >> 6));
                        out += static_cast<char>(0x80 | (cp & 0x3F));
                    } else
                    {
                        out += static_cast<char>(0xE0 | (cp >> 12));
                        out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
                        out += static_cast<char>(0x80 | (cp & 0x3F));
                    }
                    break;
                }
                default: fail("bad escape");
            }
        }
        return out;
    }

    JsonValue parseValue()
    {
        skipSpace();
        if(pos_ >= s_.size())
            fail("unexpected end");
        const char c = s_[pos_];
        if(c == '{')
        {
            ++pos_;
            JsonValue::Object obj;
            if(consume('}'))
                return JsonValue::makeObject(std::move(obj));
            do
            {
                skipSpace();
                std::string k = parseString();
                expect(':');
                obj.emplace_back(std::move(k), parseValue());
            } while(consume(','));
            expect('}');
            return JsonValue::makeObject(std::move(obj));
        }
        if(c == '[')
        {
            ++pos_;
            JsonValue::Array arr;
            if(consume(']'))
                return JsonValue::makeArray(std::move(arr));
            do
            {
                arr.push_back(parseValue());
            } while(consume(','));
            expect(']');
            return JsonValue::makeArray(std::move(arr));
        }
        if(c == '"')
            return JsonValue::makeString(parseString());
        if(consumeWord("true"))
            return JsonValue::makeBool(true);
        if(consumeWord("false"))
            return JsonValue::makeBool(false);
        if(consumeWord("null"))
            return JsonValue();
        const char* start = s_.c_str() + pos_;
        char* end = nullptr;
        const double n = std::strtod(start, &end);
        if(end == start)
            fail("unexpected character");
        pos_ += static_cast<size_t>(end - start);
        return JsonValue::makeNumber(n);
    }

    const std::string& s_;
    std::string name_;
    size_t pos_ = 0;
};
} // namespace

JsonValue parseJson(const std::string& text, const std::string& sourceName)
{
    return Parser(text, sourceName).parseDocument();
}

JsonValue parseJsonFile(const boost::filesystem::path& file)
{
    boost::filesystem::ifstream in(file, std::ios::binary);
    if(!in)
        throw std::runtime_error("cannot read " + file.string());
    const std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    return parseJson(text, file.string());
}

std::string JsonWriter::quote(const std::string& s)
{
    std::string out = "\"";
    for(const char c : s)
    {
        switch(c)
        {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\t': out += "\\t"; break;
            default:
                if(static_cast<unsigned char>(c) < 0x20)
                {
                    char buf[8];
                    std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(c));
                    out += buf;
                } else
                    out += c;
        }
    }
    return out + "\"";
}

void JsonWriter::prefix()
{
    if(stack_.empty())
        return;
    Level& l = stack_.back();
    if(l.afterKey)
    {
        l.afterKey = false;
        return;
    }
    if(!l.first && !l.newlineDone)
        out_ << ", ";
    l.first = false;
    l.newlineDone = false;
}

void JsonWriter::newline(unsigned indent)
{
    if(!stack_.empty() && !stack_.back().first)
    {
        out_ << ',';
        stack_.back().newlineDone = true;
    }
    out_ << '\n' << std::string(indent, ' ');
}

void JsonWriter::beginObject()
{
    prefix();
    out_ << '{';
    stack_.push_back(Level{});
}

void JsonWriter::endObject()
{
    stack_.pop_back();
    out_ << '}';
}

void JsonWriter::beginArray()
{
    prefix();
    out_ << '[';
    stack_.push_back(Level{});
}

void JsonWriter::endArray()
{
    stack_.pop_back();
    out_ << ']';
}

void JsonWriter::key(const std::string& k)
{
    prefix();
    out_ << quote(k) << ": ";
    stack_.back().afterKey = true;
}

void JsonWriter::raw(const std::string& value)
{
    prefix();
    out_ << value;
}

void JsonWriter::value(const std::string& s)
{
    raw(quote(s));
}

void JsonWriter::value(long n)
{
    raw(std::to_string(n));
}

} // namespace weiler::datatool
